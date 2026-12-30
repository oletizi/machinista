#!/usr/bin/env python3
"""Finalize an unmounted Pi 4/5 exFAT image with a 10 GiB system partition."""

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import stat
import struct
import subprocess
from tempfile import TemporaryDirectory

SECTOR = 512
GIB = 1024**3
SYSTEM_SIZE = 10 * GIB
MIN_AVAILABLE = 4 * GIB
BLOCK_SIZE = 4 * 1024**2
ZERO = bytes(BLOCK_SIZE)
ROOT_ENTRY = 462


def read_layout(source):
    mbr = source.read(SECTOR)
    if (len(mbr) != SECTOR or mbr[510:] != b'\x55\xaa'
            or mbr[450] not in (0x0B, 0x0C) or mbr[466] != 0x83
            or any(mbr[478:510])):
        raise ValueError('Expected an MBR with one FAT boot and one Linux partition')
    boot_start, boot_length = struct.unpack_from('<II', mbr, 454)
    root_start, root_length = struct.unpack_from('<II', mbr, 470)
    if (not boot_start or not boot_length or not root_length
            or boot_start + boot_length > root_start
            or (root_start + root_length) * SECTOR > os.fstat(source.fileno()).st_size):
        raise ValueError('Image partitions overlap or are out of range')
    return mbr, root_start * SECTOR, root_length * SECTOR


def copy_region(source, destination, length):
    digest = sha256()
    remaining = length
    while remaining:
        block = source.read(min(remaining, BLOCK_SIZE))
        if not block:
            raise EOFError('Input image is truncated')
        digest.update(block)
        if block == ZERO[:len(block)]:
            destination.seek(len(block), os.SEEK_CUR)
        else:
            destination.write(block)
        remaining -= len(block)
    destination.truncate(destination.tell())
    return digest.digest()


def digest_region(source, length):
    digest = sha256()
    while length:
        block = source.read(min(length, BLOCK_SIZE))
        if not block:
            raise EOFError('Output image is truncated')
        digest.update(block)
        length -= len(block)
    return digest.digest()


def filesystem_space(path, env):
    result = subprocess.check_output(['debugfs', '-R', 'stats', str(path)],
                                     env=env, text=True)
    stats = dict(line.split(':', 1) for line in result.splitlines() if ':' in line)
    block_size = int(stats['Block size'])
    size = int(stats['Block count']) * block_size
    available = (int(stats['Free blocks']) - int(stats['Reserved block count'])) * block_size
    return size, available


def prepare(source_path, output_path):
    if not stat.S_ISREG(source_path.lstat().st_mode):
        raise ValueError('The source must be a regular, unmounted image file')
    if output_path.exists() or output_path.is_symlink():
        raise FileExistsError(output_path)
    env = {**os.environ, 'LC_ALL': 'C'}
    with source_path.open('rb') as source, TemporaryDirectory(dir=output_path.parent) as temp:
        mbr, offset, old_size = read_layout(source)
        if old_size > SYSTEM_SIZE:
            raise ValueError('Refusing to shrink the image system partition')
        source.seek(offset)
        root = Path(temp, 'root.ext4')
        with root.open('wb') as temporary:
            copy_region(source, temporary, old_size)
        while trailer := source.read(BLOCK_SIZE):
            if trailer != ZERO[:len(trailer)]:
                raise ValueError('Unexpected data after the Linux partition')
        # resize2fs requires an offline check that records its completion.
        check = subprocess.run(['e2fsck', '-fp', str(root)], env=env)
        if check.returncode not in (0, 1):
            check.check_returncode()
        with root.open('r+b') as temporary:
            temporary.truncate(SYSTEM_SIZE)
        subprocess.run(['resize2fs', str(root)], env=env, check=True)
        subprocess.run(['e2fsck', '-fn', str(root)], env=env, check=True)
        size, available = filesystem_space(root, env)
        if size != SYSTEM_SIZE or available < MIN_AVAILABLE:
            raise ValueError('The system filesystem does not have the required update headroom')

        updated_mbr = bytearray(mbr)
        updated_mbr[ROOT_ENTRY + 5:ROOT_ENTRY + 8] = b'\xfe\xff\xff'
        struct.pack_into('<I', updated_mbr, ROOT_ENTRY + 12, SYSTEM_SIZE // SECTOR)
        output = Path(temp, 'image.img')
        with output.open('w+b') as destination, root.open('rb') as temporary:
            destination.write(updated_mbr)
            source.seek(SECTOR)
            boot_digest = copy_region(source, destination, offset - SECTOR)
            root_digest = copy_region(temporary, destination, size)
            destination.flush()
            os.fsync(destination.fileno())
            destination.seek(0)
            assert destination.read(SECTOR) == updated_mbr
            assert digest_region(destination, offset - SECTOR) == boot_digest
            assert digest_region(destination, size) == root_digest
        os.link(output, output_path)
    return dict(system_partition_bytes=size, system_available_bytes=available,
                system_start_bytes=offset, pre_system_region_sha256=boot_digest.hex())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    print(json.dumps(prepare(args.source, args.output), indent=2))


if __name__ == '__main__':
    main()
