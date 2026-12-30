#!/usr/bin/env python3
"""Provision and attach the user volume on a prepared Pi image."""
import json
from pathlib import Path
import pwd
import shutil
import subprocess
from tempfile import TemporaryDirectory


APP = Path('/home/machinista/Machinista')
VOLUME = Path('/srv/machinista-data')
STATE = Path('/var/lib/machinista/sd-data-uuid')
LABEL = 'MACHINISTA'
FOLDERS = {'samples': 'Samples', 'projects': 'Projects', 'exports': 'Exports',
           'presets/Groups': 'Sample Kits'}
SECTOR = 512
ALIGNMENT = 2048
MIN_SIZE = 512 * 1024 * 1024 // SECTOR


def run(*args, **kwargs):
    return subprocess.run(args, check=True, text=True, stdout=subprocess.PIPE, **kwargs).stdout.strip()


def mount_source(path):
    return str(Path(run('findmnt', '-n', '-o', 'SOURCE', '--mountpoint', str(path))).resolve(strict=True))


def table(disk):
    return json.loads(run('sfdisk', '--json', disk))['partitiontable']


def data_partition(disk, boot, system, mounted_uuid):
    layout = table(disk)
    if (layout['label'], layout['unit'], layout['sectorsize']) != ('dos', 'sectors', SECTOR):
        raise ValueError('Expected the Machinista MBR layout')
    parts = layout['partitions']
    if (len(parts) not in (2, 3) or [part['node'] for part in parts[:2]] != [boot, system]
            or int(parts[0]['type'], 16) not in (0xb, 0xc) or int(parts[1]['type'], 16) != 0x83):
        raise ValueError('Unexpected Machinista boot and system partitions')
    system_end = parts[1]['start'] + parts[1]['size']
    node = disk + ('p3' if disk[-1].isdigit() else '3')
    if len(parts) == 3:
        data = parts[2]
        if data['node'] != node or int(data['type'], 16) != 7 or data['start'] < system_end:
            raise ValueError('Existing data partition does not match the Machinista layout')
    else:
        if mounted_uuid:
            raise ValueError('Previously attached data partition is missing')
        start = (system_end + ALIGNMENT - 1) // ALIGNMENT * ALIGNMENT
        size = min(int(run('blockdev', '--getsz', disk)), 2**32) - start
        if size < MIN_SIZE:
            raise ValueError('SD card has insufficient free space after the system partition')
        # Format the unused tail before adding the MBR entry. An interrupted
        # format can be retried without formatting any published partition.
        loop = run('losetup', '--find', '--show', '--offset', str(start * SECTOR),
                   '--sizelimit', str(size * SECTOR), disk)
        try:
            run('/usr/sbin/mkfs.exfat', '-L', LABEL, loop)
            run('blockdev', '--flushbufs', loop)
        finally:
            run('losetup', '--detach', loop)
        if table(disk) != layout:
            raise RuntimeError('SD partition table changed during formatting')
        run('sfdisk', '--no-reread', '--no-tell-kernel', '--wipe', 'never',
            '--wipe-partitions', 'never', '--append', disk, input=f'{start},{size},7\n')
        run('sync')
    if not Path(node).is_block_device():
        run('partx', '--add', '--nr', '3', disk)
        run('udevadm', 'settle', '--timeout=10')
    return node


def attach(node, mounted_uuid):
    fields = dict(line.split('=', 1) for line in run('blkid', '-p', '-o', 'export', node).splitlines())
    uuid = fields['UUID']
    if (fields.get('TYPE'), fields.get('LABEL')) != ('exfat', LABEL) or mounted_uuid not in (None, uuid):
        raise ValueError('The expected Machinista data volume could not be identified')
    user = pwd.getpwnam('machinista')
    VOLUME.mkdir(parents=True, exist_ok=True)
    if not VOLUME.is_mount():
        run('mount', '-t', 'exfat', '-o',
            f'rw,nosuid,nodev,noexec,uid={user.pw_uid},gid={user.pw_gid},fmask=0177,dmask=0077',
            node, str(VOLUME))
    options = run('findmnt', '-n', '-o', 'OPTIONS', '--source', node, '--mountpoint', str(VOLUME))
    if 'rw' not in options.split(','):
        raise ValueError('The Machinista data volume is read-only')
    for name, label in FOLDERS.items():
        source = APP / name
        source.mkdir(parents=True, exist_ok=True)
        destination = VOLUME / label
        if not destination.exists():
            with TemporaryDirectory(prefix='.machinista-seed-', dir=VOLUME) as temporary:
                staged = Path(temporary) / label
                if mounted_uuid is None:
                    shutil.copytree(source, staged, copy_function=shutil.copyfile)
                else:
                    staged.mkdir()
                run('sync', '-f', str(VOLUME))
                staged.rename(destination)
        if not destination.is_dir():
            raise ValueError(f'{label} must be a directory on the Machinista data volume')
        if not source.is_mount():
            run('mount', '--bind', str(destination), str(source))
    run('sync', '-f', str(VOLUME))
    with TemporaryDirectory(dir=STATE.parent) as temporary:
        marker = Path(temporary) / 'uuid'
        marker.write_text(uuid + '\n')
        marker.replace(STATE)
    run('sync', '-f', str(STATE.parent))


def main():
    system = mount_source('/')
    boot = mount_source('/boot/firmware')
    parent = run('lsblk', '-ndo', 'PKNAME', system)
    if not parent or parent != run('lsblk', '-ndo', 'PKNAME', boot):
        raise ValueError('Boot and root must be on the same disk')
    uuid = STATE.read_text().strip() if STATE.exists() else None
    attach(data_partition('/dev/' + parent, boot, system, uuid), uuid)


if __name__ == '__main__':
    main()
