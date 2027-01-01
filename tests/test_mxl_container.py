import io
from pathlib import Path
import struct
import tempfile
import unittest
import warnings
import xml.etree.ElementTree as ET
import zipfile

from smart_music_recognition.mxl_container import pack_musicxml, read_musicxml_payload
from smart_music_recognition.native_export_guard import verify_native_mxl, verify_native_musicxml
from test_native_export_guard import fixture

MIME = b'application/vnd.recordare.musicxml'
MANIFEST = b'<container><rootfiles><rootfile full-path="score.musicxml" media-type="application/vnd.recordare.musicxml+xml"/></rootfiles></container>'
LEGACY = MANIFEST.replace(b'<container>', b'<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">')


class MxlContainerTests(unittest.TestCase):
    def setUp(self):
        self.parts, xml = fixture()
        self.xml = xml.encode()
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / 'score.mxl'

    def read(self, data, **kwargs):
        self.path.write_bytes(data)
        return read_musicxml_payload(self.path, **kwargs)

    def archive(self, manifest=MANIFEST, *, marker=MIME, extra=(), marker_extra=b'', score=None):
        buf = io.BytesIO()
        with warnings.catch_warnings(), zipfile.ZipFile(buf, 'w') as z:
            warnings.simplefilter('ignore', UserWarning)
            if marker is not None:
                info = zipfile.ZipInfo('mimetype')
                info.extra = marker_extra
                z.writestr(info, marker)
            z.writestr('META-INF/container.xml', manifest)
            z.writestr('score.musicxml', self.xml if score is None else score)
            for name, payload in extra:
                z.writestr(name, payload)
        return buf.getvalue()

    def test_generated_manifest_and_independent_musical_replay(self):
        data = pack_musicxml(self.xml)
        verify_native_mxl(data, self.xml)
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            root = ET.fromstring(z.read('META-INF/container.xml'))
            self.assertEqual(root.tag, 'container')
            self.assertEqual(root.attrib, {})
            self.assertEqual(root.find('rootfiles/rootfile').get('full-path'), 'score.musicxml')
            self.assertEqual(z.infolist()[0].header_offset, 0)
        self.assertEqual(struct.unpack_from('<HH', data, 26), (8, 0))
        readback = self.read(data)
        self.assertEqual(readback, self.xml)
        verify_native_musicxml(readback, (self.parts,))

    def test_alternate_rendition_and_legacy_comparison_inputs(self):
        alternatives = MANIFEST.replace(b'</rootfiles>', b'<rootfile full-path="render.pdf" media-type="application/pdf"/></rootfiles>')
        data = self.archive(alternatives, marker=None, extra=(('render.pdf', b'not evaluated'),))
        self.assertEqual(self.read(data), self.xml)
        self.assertEqual(self.read(self.archive(LEGACY)), self.xml)
        self.assertEqual(self.read(self.archive(MANIFEST.replace(b' media-type="application/vnd.recordare.musicxml+xml"', b''))), self.xml)
        with self.assertRaises(ValueError):
            verify_native_mxl(self.archive(LEGACY), self.xml)

    def test_first_root_authoritative_no_fallback(self):
        for first in (b'<rootfile full-path="render.pdf" media-type="application/pdf"/>',
                      b'<rootfile full-path="missing.xml"/>'):
            manifest = MANIFEST.replace(b'<rootfiles>', b'<rootfiles>' + first)
            with self.subTest(first=first), self.assertRaises(ValueError):
                self.read(self.archive(manifest, extra=(('render.pdf', b'pdf'),)))

    def test_nested_root_and_missing_namespace_rejected(self):
        for manifest in (MANIFEST.replace(b'<rootfiles>', b'<extra><rootfiles>').replace(b'</rootfiles>', b'</rootfiles></extra>'),
                         MANIFEST.replace(b'</container>', b'<rootfiles/></container>'),
                         MANIFEST.replace(b'<container>', b'<container xmlns="urn:unknown">')):
            with self.subTest(manifest=manifest), self.assertRaises(ValueError):
                self.read(self.archive(manifest))

    def test_duplicate_selected_member_or_manifest_rejected(self):
        for name in ('score.musicxml', 'META-INF/container.xml', 'mimetype'):
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.read(self.archive(extra=((name, b'duplicate'),)))

    def test_path_aliases_and_wrong_mime_rejected(self):
        for name in ('/score.musicxml', '../score.musicxml', './score.musicxml', 'a//score.musicxml', 'C:score.musicxml', 'a\\score.musicxml'):
            manifest = MANIFEST.replace(b'score.musicxml', name.encode())
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.read(self.archive(manifest, extra=((name, self.xml),)))
        with self.assertRaises(ValueError):
            self.read(self.archive(marker=b'application/zip'))

    def test_bounds_and_unsupported_score_types(self):
        self.assertEqual(self.read(self.xml), self.xml)
        for data in (self.xml, self.archive()):
            with self.subTest(size=len(data)), self.assertRaises(ValueError):
                self.read(data, max_score_bytes=len(self.xml)-1)
        for data in (b'<score-timewise/>', self.archive(score=b'<opus/>')):
            with self.assertRaises(ValueError):
                self.read(data)
        with self.assertRaises(ValueError):
            self.read(self.archive(MANIFEST + b' ' * (1024*1024)))

    def test_strict_guard_rejects_noncanonical_generated_header(self):
        for data in (b'prefix' + self.archive(), self.archive(marker_extra=b'\x99\x99\x00\x00'),
                     self.archive(MANIFEST.replace(b'<container>', b'<container version="1.0">'))):
            with self.subTest(size=len(data)), self.assertRaises(ValueError):
                verify_native_mxl(data, self.xml)
        # Modify only local flags; the central directory still claims no encryption.
        changed = bytearray(self.archive())
        struct.pack_into('<H', changed, 6, 1)
        with self.assertRaises((ValueError, RuntimeError, zipfile.BadZipFile)):
            verify_native_mxl(bytes(changed), self.xml)

    def test_exact_payload_and_alternate_root_preserved_as_separate_concerns(self):
        changed = self.xml.replace(b'<staff>2</staff>', b'<staff>1</staff>')
        data = pack_musicxml(changed)
        self.assertEqual(self.read(data), changed)
        with self.assertRaises(ValueError):
            verify_native_mxl(data, self.xml)
        with self.assertRaises(ValueError):
            verify_native_musicxml(changed, (self.parts,))


if __name__ == '__main__':
    unittest.main()
