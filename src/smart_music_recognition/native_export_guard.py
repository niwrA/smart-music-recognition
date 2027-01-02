"""Independent checks for the fixed-context native MusicXML export subset.

This is a serialization and declared-source-scope guard, not OMR validation.
No unknown staff, source bar or musical event is manufactured to pass it.
"""
from fractions import Fraction
import xml.etree.ElementTree as ET


# Deliberately independent of the exporter's type-selection table.
_TYPE = dict(zip(('whole', 'half', 'quarter', 'eighth', '16th', '32nd'),
                 (Fraction(4, 2**i) for i in range(6))))
_CLEF = {'treble-clef': ('G', '2'), 'bass-clef': ('F', '4'),
         'alto-clef': ('C', '3'), 'tenor-clef': ('C', '4')}


def validate_export_source_matrix(parts):
    """One physical score, fixed declared staves, aligned physical bars.

    This conservative subset requires at least one timed event (including
    an explicit rest) on every declared staff in every bar. An unrepresented
    staff is not inferred to be silent. Separate source part files and
    deliberately empty cross-staff measures need a richer scope contract.
    """
    parts = tuple(parts)
    columns = None
    reverse = {}
    forward = {}
    for p in parts:
        physical = []
        expected = set(range(1, len(p.clefs) + 1))
        for m in p.measures:
            if not m.events or {e.binding.part_staff for e in m.events} != expected:
                raise ValueError('declared staff missing or outside timed measure scope')
            if any(not set(v.staff_numbers) <= expected for v in m.voices):
                raise ValueError('voice declares unknown staff')
            locations = {(e.source.page, e.binding.system, e.source.measure)
                         for e in m.events + m.graces}
            if len(locations) != 1:
                raise ValueError('output bar mixes physical source bars')
            location = next(iter(locations))
            if location[2] is None or min(location) < 0:
                raise ValueError('physical source bar unresolved')
            physical.append(location)
            for e in m.events + m.graces:
                b = e.binding
                key = (b.page, b.system, p.id, b.part_staff)
                if reverse.setdefault(key, b.staff) != b.staff:
                    raise ValueError('one part staff aliases multiple physical staves')
                physical_key = (b.page, b.staff)
                owner = (b.system, p.id, b.part_staff)
                if forward.setdefault(physical_key, owner) != owner:
                    raise ValueError('physical staff aliases multiple owners')
        if any(a >= b for a, b in zip(physical, physical[1:])):
            raise ValueError('physical source bars reused or out of order')
        if columns is not None and physical != columns:
            raise ValueError('parts are not aligned to the same physical source bars')
        columns = physical
    # Source glyph ordinals are page-local, not staff-local. A second
    # part or bar cannot legitimize reusing a physical head or rest.
    source_members = set()
    for p in parts:
        for m in p.measures:
            for e in m.events + m.graces:
                s = e.source
                for member in [h.id for h in s.heads] if s.heads else [s.rest_id]:
                    identity = (s.page, member)
                    if identity in source_members:
                        raise ValueError('duplicate source event member across score')
                    source_members.add(identity)


def _shape(node, tags, attributes=()):
    """Strict generated subset, not a general MusicXML schema validator."""
    if (node is None or tuple(c.tag for c in node) != tuple(tags)
            or set(node.attrib) - set(attributes)):
        raise ValueError('unexpected generated XML structure or attributes')


def _note_shape(n):
    # The exporter writes only these elements, in this order, at most once.
    order = ('grace', 'chord', 'pitch', 'rest', 'duration', 'voice',
             'type', 'dot', 'accidental', 'staff')
    tags = tuple(c.tag for c in n)
    if any(t not in order for t in tags) or tags != tuple(t for t in order if t in tags):
        raise ValueError('unexpected generated note sequence')
    _shape(n, tags)
    for c in n:
        if c.tag == 'pitch':
            _shape(c, ('step', 'alter', 'octave') if c.find('alter') is not None
                   else ('step', 'octave'))
            for v in c: _shape(v, ())
        else:
            _shape(c, (), ('slash',) if c.tag == 'grace' else
                   ('measure',) if c.tag == 'rest' else ())
            if c.tag == 'rest' and c.get('measure') not in (None, 'yes'):
                raise ValueError('unsupported generated rest attribute')


def _attribute_shape(a, first, staff_count):
    tags = ('divisions', 'key', 'time', 'staves') + ('clef',)*staff_count if first else ('divisions',)
    _shape(a, tags)
    for c in a:
        children = {'key': ('fifths',), 'time': ('beats', 'beat-type'),
                    'clef': ('sign', 'line')}.get(c.tag, ())
        _shape(c, children, ('number',) if c.tag == 'clef' else ())
        for v in c: _shape(v, ())


def _pitch(n):
    p = n.find('pitch')
    r = n.find('rest')
    if n.find('unpitched') is not None or (p is None) == (r is None):
        raise ValueError('exactly one supported pitch or rest required')
    if p is None:
        return None
    step = p.findtext('step')
    if step not in tuple('ABCDEFG'):
        raise ValueError('invalid pitch step')
    return step, int(p.findtext('alter', '0')), int(p.findtext('octave'))


def _read_measure(mm, capacity):
    """Reconstruct ordered events with an independent MusicXML cursor."""
    div = int(mm.findtext('attributes/divisions', '0'))
    if div <= 0 or len(mm.findall('attributes')) != 1:
        raise ValueError('one positive divisions context required')
    cursor = Fraction(0)
    rows = []
    previous_note = False
    for n in mm:
        if n.tag == 'attributes':
            if previous_note or rows or cursor:
                raise ValueError('mid-measure attributes unsupported')
            continue
        if n.tag == 'backup':
            _shape(n, ('duration',))
            _shape(n[0], ())
            d = Fraction(int(n.findtext('duration')), div)
            if d <= 0 or cursor != capacity or d != capacity:
                raise ValueError('backup does not return a complete voice to zero')
            cursor -= d
            previous_note = False
            continue
        if n.tag != 'note':
            raise ValueError('unsupported exported measure element')
        _note_shape(n)
        g = n.find('grace')
        grace = g is not None
        p = _pitch(n)
        rest = n.find('rest')
        whole = rest is not None and rest.get('measure') == 'yes'
        d = Fraction(0) if grace else Fraction(int(n.findtext('duration')), div)
        if (grace and (n.find('duration') is not None or p is None or g.get('slash') not in ('yes', 'no'))
                or not grace and d <= 0):
            raise ValueError('invalid timed or grace event')
        dots = len(n.findall('dot'))
        if whole:
            if grace or d != capacity or n.find('type') is not None or dots:
                raise ValueError('invalid whole-measure rest')
            written = d
        else:
            typ = n.findtext('type')
            if typ not in _TYPE or dots not in (0, 1):
                raise ValueError('unsupported written rhythm')
            written = _TYPE[typ] * (Fraction(3, 2) if dots else 1)
            if not grace and written != d:
                raise ValueError('written and timed durations differ')
        voice = n.findtext('voice')
        staff = int(n.findtext('staff'))
        if not voice or staff < 1:
            raise ValueError('missing voice or staff')
        member = (p, n.findtext('accidental'))
        tail = (d, voice, staff, grace, g.get('slash') == 'yes' if grace else False, written, whole)
        if n.find('chord') is not None:
            if not previous_note or p is None or not rows or rows[-1][1:8] != tail or rows[-1][8][0][0] is None:
                raise ValueError('chord member has no compatible immediate anchor')
            rows[-1] = rows[-1][:8] + (rows[-1][8] + (member,),)
        else:
            rows.append((cursor,) + tail + ((member,),))
            cursor += d
        if cursor > capacity:
            raise ValueError('voice exceeds measure capacity')
        previous_note = True
    if cursor != capacity:
        raise ValueError('incomplete final voice')
    return tuple(rows)


def _expected_rows(m):
    # Check that projecting by voice and grace anchor cannot discard any
    # source event before the independent XML comparison takes place.
    voices = {v.id: set(v.staff_numbers) for v in m.voices}
    if len(voices) != len(m.voices) or not voices:
        raise ValueError('unique declared voices required')
    identities = set()
    def identity(e):
        return (f'{e.source.page}:r:{e.source.rest_id}' if e.source.rest_id is not None
                else f'{e.source.page}:h:' + ','.join(str(h.id) for h in e.source.heads))
    for e in m.events + m.graces:
        s = e.source
        if (e.voice not in voices or e.binding.part_staff not in voices[e.voice]
                or e.binding.page != s.page):
            raise ValueError('source event outside declared voice or page scope')
        if (bool(s.heads) == (s.rest_id is not None)
                or len(s.heads) != len(e.pitches)
                or any(p is None or p.alter is None for p in e.pitches)):
            raise ValueError('incomplete source pitch or rest membership')
        for member in [h.id for h in s.heads] if s.heads else [s.rest_id]:
            key = (s.page, member)
            if key in identities:
                raise ValueError('duplicate source event member')
            identities.add(key)
    anchors = {identity(e): e for e in m.events}
    for g in m.graces:
        a = anchors.get(g.link.anchor)
        if (a is None or not a.source.heads or not g.source.heads
                or (g.voice, g.binding.part_staff, g.onset) !=
                   (a.voice, a.binding.part_staff, a.onset)):
            raise ValueError('unresolved grace anchor or voice')
    rows = []
    for v in m.voices:
        for e in sorted((e for e in m.events if e.voice == v.id), key=lambda e: e.onset):
            # This identity is independently reconstructed from physical heads.
            anchor = identity(e)
            graces = sorted((g for g in m.graces if g.link.anchor == anchor), key=lambda g: g.source.x)
            for q in graces + [e]:
                grace = q is not e
                members = tuple(((p.letter, p.alter, p.octave),
                                 {'double_sharp': 'double-sharp', 'double_flat': 'flat-flat'}.get(h.explicit_accidental, h.explicit_accidental))
                                for h, p in zip(q.source.heads, q.pitches)) or ((None, None),)
                rows.append((q.onset, q.duration, q.voice, q.binding.part_staff, grace,
                             q.link.slash if grace else False, q.link.written_duration if grace else q.duration,
                             q.source.rhythm.basis == 'whole-measure-rest', members))
    return tuple(rows)


def verify_native_musicxml(xml, parts):
    """Check actual serialized semantics against the source-owned model.

    Reject a different part/measure matrix, missing context, incorrect XML
    time cursor, dropped or reassigned events, chord/rest changes, pitches,
    written durations, explicit accidentals or grace order. Does not certify
    visual source completeness or import into a particular application.
    """
    parts = tuple(parts)
    validate_export_source_matrix(parts)
    root = ET.fromstring(xml)
    if root.tag != 'score-partwise' or root.get('version') != '4.0':
        raise ValueError('MusicXML 4.0 score-partwise export required')
    # Only the emitted score envelope is supported. Hidden instrument or
    # playback declarations must not pass a successful note-cursor audit.
    tags = ('movement-title',) if root.find('movement-title') is not None else ()
    _shape(root, tags + ('part-list',) + ('part',)*len(parts), ('version',))
    if tags:
        _shape(root[0], ())
    part_list = root.find('part-list')
    _shape(part_list, ('score-part',)*len(parts))
    for q in part_list:
        _shape(q, ('part-name',), ('id',))
        _shape(q[0], ())
    declared = [(p.get('id'), p.findtext('part-name')) for p in part_list]
    actual = root.findall('part')
    if declared != [(p.id, p.name) for p in parts] or [p.get('id') for p in actual] != [p.id for p in parts]:
        raise ValueError('serialized part matrix differs')
    for p, xp in zip(parts, actual):
        _shape(xp, ('measure',)*len(p.measures), ('id',))
        ms = xp.findall('measure')
        if [m.get('number') for m in ms] != [m.number for m in p.measures]:
            raise ValueError('serialized measure matrix differs')
        capacity = Fraction(4*p.meter[0], p.meter[1])
        for i, (m, mm) in enumerate(zip(p.measures, ms)):
            _shape(mm, tuple(c.tag for c in mm), ('number',))
            a = mm.find('attributes')
            if a is None or mm[0] is not a:
                raise ValueError('missing initial measure attributes')
            _attribute_shape(a, i == 0, len(p.clefs))
            if i == 0:
                if (a.findtext('key/fifths') != str(p.fifths)
                        or a.findtext('time/beats') != str(p.meter[0])
                        or a.findtext('time/beat-type') != str(p.meter[1])
                        or a.findtext('staves') != str(len(p.clefs))
                        or [(c.get('number'), c.findtext('sign'), c.findtext('line')) for c in a.findall('clef')]
                        != [(str(j), *_CLEF[c]) for j, c in enumerate(p.clefs, 1)]):
                    raise ValueError('serialized key, meter or staff context differs')
            if _read_measure(mm, capacity) != _expected_rows(m):
                raise ValueError('serialized musical events differ from owned model')


def verify_native_mxl(data, xml):
    """Check exact generated MXL bytes against the MusicXML 4.0 contract."""
    from io import BytesIO
    import struct
    import zipfile
    with zipfile.ZipFile(BytesIO(data)) as z:
        names = z.namelist()
        if names != ['mimetype', 'META-INF/container.xml', 'score.musicxml']:
            raise ValueError('unexpected or duplicate MXL members')
        marker = z.getinfo('mimetype')
        if (marker.header_offset != 0 or marker.compress_type != zipfile.ZIP_STORED
                or marker.flag_bits & 1 or marker.extra
                or z.read('mimetype') != b'application/vnd.recordare.musicxml'):
            raise ValueError('invalid MXL mimetype')
        # The local header is independent of the ZIP central directory.
        if (data[:4] != b'PK\x03\x04' or len(data) < 38
                or struct.unpack_from('<H', data, 6)[0] & 1
                or struct.unpack_from('<H', data, 8)[0] != 0
                or struct.unpack_from('<HH', data, 26) != (8, 0)
                or data[30:38] != b'mimetype'):
            raise ValueError('invalid MXL local mimetype header')
        c = ET.fromstring(z.read('META-INF/container.xml'))
        if (c.tag != 'container' or c.attrib or len(c) != 1
                or c[0].tag != 'rootfiles' or c[0].attrib or len(c[0]) != 1):
            raise ValueError('invalid MusicXML container structure')
        r = c[0][0]
        if (r.tag != 'rootfile' or len(r) or r.attrib != {
                'full-path': 'score.musicxml',
                'media-type': 'application/vnd.recordare.musicxml+xml'}
                or z.read('score.musicxml') != xml or z.testzip() is not None):
            raise ValueError('MXL rootfile or integrity differs')
