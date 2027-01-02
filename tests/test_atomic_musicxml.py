"""Original synthetic tests for unattended exact-byte score publication."""
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from smart_music_recognition.mxl_container import (
    pack_musicxml, read_musicxml_payload, write_verified_musicxml)
from smart_music_recognition.native_export_guard import verify_native_mxl

XML = b'<score-partwise version="4.0"><part-list><score-part id="P"><part-name>Test</part-name></score-part></part-list><part id="P"><measure number="1"><attributes><divisions>1</divisions><time><beats>1</beats><beat-type>4</beat-type></time></attributes><note><rest/><duration>1</duration><voice>1</voice><type>quarter</type><staff>1</staff></note></measure></part></score-partwise>'


class AtomicMusicxmlTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)

    def write(self, path, xml=XML, verifier=verify_native_mxl):
        write_verified_musicxml(path, xml, verify_mxl=verifier)

    def assert_only(self, path, expected):
        self.assertEqual(list(self.directory.iterdir()), [path])
        self.assertEqual(path.read_bytes(), expected)

    def test_reproducible_container_and_canonical_header(self):
        first = pack_musicxml(XML)
        with patch('time.localtime', side_effect=AssertionError('wall clock used')):
            second = pack_musicxml(XML)
        self.assertEqual(first, second)
        verify_native_mxl(first, XML)
        with zipfile.ZipFile(io.BytesIO(first)) as archive:
            self.assertTrue(all(i.date_time == (1980, 1, 1, 0, 0, 0)
                                for i in archive.infolist()))
            self.assertEqual(archive.testzip(), None)

    def test_successful_replace_and_exact_import_for_each_format(self):
        for suffix in ('.musicxml', '.xml', '.mxl'):
            with self.subTest(suffix=suffix):
                path = self.directory / ('score' + suffix)
                path.write_bytes(b'old')
                self.write(path)
                self.assertEqual(read_musicxml_payload(path), XML)
                self.assert_only(path, pack_musicxml(XML) if suffix == '.mxl' else XML)
                path.unlink()

    def test_invalid_xml_never_replaces_existing_file(self):
        path = self.directory / 'score.musicxml'
        path.write_bytes(XML)
        for invalid in (b'<broken>', b'<score-timewise/>'):
            with self.subTest(invalid=invalid), self.assertRaises((ValueError, SyntaxError)):
                self.write(path, invalid)
            self.assert_only(path, XML)

    def test_strict_mxl_rejection_never_stages(self):
        path = self.directory / 'score.mxl'
        old = pack_musicxml(XML)
        path.write_bytes(old)
        def reject(*args):
            raise ValueError('container verification failed')
        with self.assertRaisesRegex(ValueError, 'verification failed'):
            self.write(path, verifier=reject)
        self.assert_only(path, old)

    def test_io_failures_preserve_existing_and_remove_stage(self):
        for operation in ('fsync', 'replace'):
            with self.subTest(operation=operation):
                path = self.directory / 'score.mxl'
                old = pack_musicxml(XML)
                path.write_bytes(old)
                with patch('smart_music_recognition.mxl_container.os.' + operation,
                           side_effect=OSError('injected I/O failure')):
                    with self.assertRaisesRegex(OSError, 'injected'):
                        self.write(path)
                self.assert_only(path, old)
                path.unlink()

    def test_stage_reader_disagreement_blocks_publication(self):
        path = self.directory / 'score.mxl'
        old = pack_musicxml(XML)
        path.write_bytes(old)
        with patch('smart_music_recognition.mxl_container.read_musicxml_payload',
                   return_value=b'<score-partwise/>'):
            with self.assertRaisesRegex(ValueError, 'staged score differs'):
                self.write(path)
        self.assert_only(path, old)

    def test_missing_destination_remains_missing_on_failure(self):
        path = self.directory / 'score.musicxml'
        with patch('smart_music_recognition.mxl_container.os.replace',
                   side_effect=OSError('injected')):
            with self.assertRaises(OSError):
                self.write(path)
        self.assertEqual(list(self.directory.iterdir()), [])

    def test_unsupported_format_never_creates_file(self):
        with self.assertRaisesRegex(ValueError, 'extension'):
            self.write(self.directory / 'score.pdf')
        self.assertEqual(list(self.directory.iterdir()), [])


if __name__ == '__main__':
    unittest.main()
