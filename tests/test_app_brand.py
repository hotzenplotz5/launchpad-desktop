from pathlib import Path
import struct
from unittest import TestCase
from xml.etree import ElementTree

from launchpad_desktop.app_brand import ASSET, ICON_SIZES, encode_ico


class AppBrandTests(TestCase):
    def test_original_vector_asset_is_self_contained(self):
        root = ElementTree.parse(ASSET).getroot()
        self.assertEqual(root.get("viewBox"), "0 0 256 256")
        self.assertEqual({e.tag.split("}")[-1] for e in root.iter()}, {"svg", "rect", "path"})
        self.assertFalse(any("href" in k for e in root.iter() for k in e.attrib))

    def test_ico_sizes_offsets_and_bitmap_header(self):
        blob = encode_ico((s, bytes(s * s * 4)) for s in ICON_SIZES)
        self.assertEqual(struct.unpack_from("<HHH", blob), (0, 1, len(ICON_SIZES)))
        end = 6 + 16 * len(ICON_SIZES)
        for i, size in enumerate(ICON_SIZES):
            w, h, _, _, planes, bpp, length, offset = struct.unpack_from("<BBBBHHII", blob, 6 + 16 * i)
            self.assertEqual((w or 256, h or 256, planes, bpp, offset), (size, size, 1, 32, end))
            self.assertEqual(struct.unpack_from("<IiiHH", blob, offset), (40, size, size * 2, 1, 32))
            end += length
        self.assertEqual(end, len(blob))

    def test_bitmap_bottom_up_and_transparency_mask(self):
        top = bytes((0, 0, 255, 255, 0, 0, 0, 0))
        bottom = bytes((255, 0, 0, 255, 0, 255, 0, 255))
        blob = encode_ico([(2, top + bottom)])
        self.assertEqual(blob[62:78], bottom + top)
        self.assertEqual(blob[78:], b"\x00\x00\x00\x00\x40\x00\x00\x00")

    def test_invalid_images_rejected(self):
        for images in ([], [(0, b"")], [(257, b"")], [(16, b"x")]):
            with self.assertRaises(ValueError):
                encode_ico(images)
