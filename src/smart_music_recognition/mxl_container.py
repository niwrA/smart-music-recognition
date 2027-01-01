"""MusicXML 4.0 packaging and bounded, explicit comparator input selection."""
from io import BytesIO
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
        archive.writestr('mimetype', MXL_MIME, compress_type=zipfile.ZIP_STORED)
        archive.writestr(CONTAINER, manifest, compress_type=zipfile.ZIP_DEFLATED)
        archive.writestr(SCORE, xml, compress_type=zipfile.ZIP_DEFLATED)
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
