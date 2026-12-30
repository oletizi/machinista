import unittest

from tools.build_beta_image import image_boot_cmdline


class PiImageBootTests(unittest.TestCase):
    def test_shared_data_image_reserves_space_before_firstboot(self):
        original = ('console=serial0,115200 root=PARTUUID=f522edea-02 '
                    'rootfstype=ext4 fsck.repair=yes rootwait resize '
                    'init=/usr/lib/raspi-config/init_resize.sh\n')
        args = image_boot_cmdline(original, shared_sd=True)
        self.assertEqual(args, 'console=serial0,115200 root=PARTUUID=f522edea-02 '
                               'rootfstype=ext4 fsck.repair=yes rootwait '
                               'cfg80211.ieee80211_regdom=DE\n')

    def test_legacy_image_retains_stock_resize(self):
        original = 'root=PARTUUID=f522edea-02 rootwait resize cfg80211.ieee80211_regdom=GB\n'
        args = image_boot_cmdline(original, shared_sd=False)
        self.assertEqual(args, 'root=PARTUUID=f522edea-02 rootwait resize '
                               'cfg80211.ieee80211_regdom=DE\n')
