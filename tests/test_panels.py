# SPDX-License-Identifier: GPL-3.0-only
from pathlib import Path
import struct
from tempfile import TemporaryDirectory
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZipFile
import zlib

from kmtoolkit import id4, layout, panels


class TestPanels(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.folder = Path(temp.name) / "km"
        layout.build(cls.folder)
        cls.xml = cls.folder / (layout.NAME+".xml")
        cls.images = cls.folder / (layout.NAME+"_ALL_Images.zip")
        with ZipFile(cls.images) as z:
            cls.files = [(k, z.read(k)) for k in z.namelist()]

    def setUp(self):
        self.xml.write_bytes(layout.make_xml())
        layout.archive(self.images, self.files)

    def wrong(self, items, pattern):
        layout.archive(self.images, items)
        with self.assertRaisesRegex(ValueError, pattern):
            id4.inspect(self.folder)

    def test_geometry(self):
        state = ET.parse(self.xml).find(".//hmiState")
        for i,width in enumerate(layout.WIDTHS):
            fields = panels.fields(state, i)
            self.assertEqual(len(fields), 17)
            self.assertEqual(fields[-1].x + fields[-1].width//2, width//2)

    def test_missing_picture(self):
        self.wrong(self.files[:1], "Bildarchiv")

    def test_swapped_pictures(self):
        self.wrong([(k, self.files[1-i][1]) for i,(k, _) in enumerate(self.files)], "Bildformat")

    def test_changed_pixel_data(self):
        (k,data),other = self.files
        self.wrong([(k,data[:50]+bytes([data[50]^1])+data[51:]),other], "Prüfsumme")
        self.wrong([(k,data[:-12]),other], "Unvollständig")

    def test_invalid_pixel_rows(self):
        (k,data),other = self.files
        stride = 3*layout.WIDTHS[0]+1
        size = stride*layout.HEIGHT
        for raw in (bytes(size+1), bytes(size-1), b"\x05"+bytes(size-1)):
            packed = zlib.compress(raw)
            body = b"IDAT"+packed
            block = struct.pack(">I",len(packed))+body+struct.pack(">I",zlib.crc32(body))
            self.wrong([(k,data[:33]+block+data[-12:]),other], "PNG-Zeilen")

    def test_bad_image_assignment(self):
        self.xml.write_bytes(self.xml.read_bytes().replace(b'imageId="55001"',b'imageId="55000"'))
        with self.assertRaisesRegex(ValueError,"Bildzuordnung"):
            id4.inspect(self.folder)

    def test_inactive_button(self):
        tree = ET.parse(self.xml)
        tree.find(".//button/properties/property[@id='2']").set("value","false")
        tree.write(self.xml, encoding="utf-8")
        with self.assertRaisesRegex(ValueError,"Feldeigenschaft"):
            id4.inspect(self.folder)

    def test_duplicate_component(self):
        tree = ET.parse(self.xml)
        buttons = tree.findall(".//button")
        buttons[0].set("id",buttons[1].get("id"))
        tree.write(self.xml, encoding="utf-8")
        with self.assertRaisesRegex(ValueError,"Komponenten-ID"):
            id4.inspect(self.folder)

    def test_short_layout(self):
        tree = ET.parse(self.xml)
        x = tree.find(".//button/properties/property[@id='20']/condition/assignments")
        x.remove(x[1])
        tree.write(self.xml, encoding="utf-8")
        with self.assertRaisesRegex(ValueError,"Layoutbedingung"):
            id4.inspect(self.folder)

    def test_overlap_or_out_of_bounds_only_in_compact_mode(self):
        tree = ET.parse(self.xml)
        pos = tree.find(".//button/properties/property[@id='20']//assignment[@conditionValue='1']")
        for problem, text in [("172","überlappt"),("-1","außerhalb"),("680","außerhalb")]:
            pos.set("value",problem)
            tree.write(self.xml,encoding="utf-8")
            with self.assertRaisesRegex(ValueError,text):
                id4.inspect(self.folder)
