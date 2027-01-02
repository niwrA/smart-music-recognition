"""MusicXML 4.0 packaging and bounded, explicit comparator input selection."""
from io import BytesIO
import os
import tempfile
from pathlib import Path
import xml.etree.ElementTree as ET
import zipfile

MXL_MIME = b'application/vnd.recordare.musicxml'
XML_MIME = 'application/vnd.recordare.musicxml+xml'
CONTAINER = 'META-INF/container.xml'
SCORE = 'score.musicxml'
_LEGACY = '{urn:oasis:names:tc:opendocument:xmlns:container}'
_MAX_MANIFEST = 1024 * 1024
_DEFAULT_LIMIT = 64 * 1024 * 1024


def pack_musicxml(xml):
    """Package the already checked, exact XML bytes without changing them."""
    if not isinstance(xml, bytes) or not xml:
        raise ValueError('nonempty MusicXML bytes required')
    root = ET.Element('container')
    roots = ET.SubElement(root, 'rootfiles')
    ET.SubElement(roots, 'rootfile', {'full-path': SCORE, 'media-type': XML_MIME})
    manifest = ET.tostring(root, encoding='utf-8', xml_declaration=True)
    buf = BytesIO()
    with zipfile.ZipFile(buf, 'w') as archive:
        for name, payload, compression in (
                ('mimetype', MXL_MIME, zipfile.ZIP_STORED),
                (CONTAINER, manifest, zipfile.ZIP_DEFLATED),
                (SCORE, xml, zipfile.ZIP_DEFLATED)):
            # Fixed ZIP metadata: recognition evidence must not depend on clock
            # or platform. The first member has no extra field or compression.
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o600 << 16
            archive.writestr(info, payload, compress_type=compression)
    return buf.getvalue()


def _read_member(archive, name, limit):
    try:
        info = archive.getinfo(name)
    except KeyError as exc:
        raise ValueError('declared MXL member is missing') from exc
    if info.is_dir() or info.flag_bits & 1 or info.file_size > limit:
        raise ValueError('invalid or oversized MXL member')
    with archive.open(info) as member:
        data = member.read(limit + 1)
    if len(data) > limit or len(data) != info.file_size:
        raise ValueError('MXL member size differs or exceeds limit')
    return data


def _primary_root(manifest):
    root = ET.fromstring(manifest)
    if root.tag not in ('container', _LEGACY + 'container'):
        raise ValueError('unsupported MXL manifest root')
    prefix = _LEGACY if root.tag.startswith(_LEGACY) else ''
    if len(root) != 1 or root[0].tag != prefix + 'rootfiles':
        raise ValueError('one explicit MXL rootfiles element required')
    roots = root[0]
    if not len(roots) or any(r.tag != prefix + 'rootfile' for r in roots):
        raise ValueError('explicit MXL rootfile list required')
    first = roots[0]
    if first.get('media-type', XML_MIME) != XML_MIME:
        raise ValueError('first MXL rootfile must be MusicXML')
    name = first.get('full-path', '')
    # Never extract paths or guess a replacement XML member. Reject aliases.
    if (not name or '\\' in name or ':' in name or '\x00' in name
            or any(p in ('', '.', '..') for p in name.split('/'))
            or name in ('mimetype', CONTAINER)):
        raise ValueError('invalid primary MXL path')
    return name


def read_musicxml_payload(path, *, max_score_bytes=_DEFAULT_LIMIT):
    """Read exact score-partwise bytes; no alignment or musical corrections.

    Support the first declared root and alternate renditions as specified by
    MusicXML 4.0, older archives without mimetype, and the known historical
    SMR container namespace. Other namespaces, duplicate names, ambiguous
    manifests, and unsupported score types fail rather than choosing a file.
    Only selected members are decompressed; this is not full archive validation.
    """
    if type(max_score_bytes) is not int or max_score_bytes <= 0:
        raise ValueError('positive MusicXML byte limit required')
    with Path(path).open('rb') as stream:
        if zipfile.is_zipfile(stream):
            with zipfile.ZipFile(stream) as archive:
                names = archive.namelist()
                if len(names) != len(set(names)):
                    raise ValueError('duplicate MXL member names')
                if 'mimetype' in names and _read_member(archive, 'mimetype', 128) != MXL_MIME:
                    raise ValueError('unexpected MXL mimetype')
                name = _primary_root(_read_member(archive, CONTAINER, _MAX_MANIFEST))
                xml = _read_member(archive, name, max_score_bytes)
        else:
            stream.seek(0)
            xml = stream.read(max_score_bytes + 1)
            if len(xml) > max_score_bytes:
                raise ValueError('MusicXML payload exceeds limit')
    if ET.fromstring(xml).tag.rsplit('}', 1)[-1] != 'score-partwise':
        raise ValueError('score-partwise comparison input required')
    return xml


def write_verified_musicxml(path, xml, *, verify_mxl):
    """Publish an already musically verified XML payload via same-directory replace.

    MXL must pass the caller's independent strict container verifier before
    staging. The staged file is then parsed through the consumer reader and
    must reproduce the exact XML bytes before replacing the destination.
    No destination is truncated on validation, write, or replacement failure.
    Atomic replacement is per file, not a transaction across score formats;
    directory crash durability and concurrent-writer arbitration are not
    guaranteed. Temporary files are private and removed on ordinary failure.
    """
    path = Path(path)
    if not isinstance(xml, bytes) or not xml:
        raise ValueError('nonempty verified MusicXML bytes required')
    suffix = path.suffix.lower()
    if suffix == '.mxl':
        data = pack_musicxml(xml)
        verify_mxl(data, xml)
    elif suffix in ('.xml', '.musicxml'):
        data = xml
    else:
        raise ValueError('MusicXML or MXL extension required')
    staged = None
    try:
        # Same filesystem as the destination, without following a destination
        # symlink or opening/truncating an existing score.
        with tempfile.NamedTemporaryFile(mode='wb', dir=path.parent,
                                         prefix='.smr-', suffix=suffix,
                                         delete=False) as stream:
            staged = Path(stream.name)
            if stream.write(data) != len(data):
                raise OSError('incomplete staged score write')
            stream.flush()
            os.fsync(stream.fileno())
        if read_musicxml_payload(staged, max_score_bytes=len(xml)) != xml:
            raise ValueError('staged score differs from verified XML')
        if staged.read_bytes() != data:
            raise ValueError('staged score bytes differ from verified payload')
        os.replace(staged, path)
        staged = None
    finally:
        if staged is not None:
            staged.unlink(missing_ok=True)
