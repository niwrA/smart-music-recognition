import unittest
from fractions import Fraction as F
from types import SimpleNamespace as N
import xml.etree.ElementTree as ET

from smart_music_recognition.native_export_guard import (
    validate_export_source_matrix, verify_native_musicxml, verify_native_mxl)


def event(staff, physical, voice, onset, duration, ids=(), pitches=(), *, bar=0, grace=None, whole=False):
    s = N(page=1, measure=bar, x=10+float(onset), rest_id=None if ids else 99,
          heads=tuple(N(id=i, explicit_accidental=None) for i in ids),
          rhythm=N(basis='whole-measure-rest' if whole else 'fixture'))
    q = N(source=s, binding=N(page=1, system=0, staff=physical, part_staff=staff),
          voice=voice, onset=F(onset), duration=F(duration),
          pitches=tuple(N(letter=l, alter=a, octave=o) for l,a,o in pitches))
    if grace is not None:
        q.link = grace
    return q


def fixture():
    e1 = event(1,0,'u',0,1,(1,2),(('C',0,4),('E',0,4)))
    e2 = event(1,0,'u',1,1)
    e3 = event(2,1,'l',0,2,(3,),(('G',-1,3),))
    g = event(1,0,'u',0,0,(4,),(('D',0,4),),
              grace=N(anchor='1:h:1,2',slash=True,written_duration=F(1,2)))
    g.source.x = 9
    e3.source.heads[0].explicit_accidental = 'flat'
    m = N(number='1',events=(e1,e2,e3),graces=(g,),
          voices=(N(id='u',staff_numbers=(1,)),N(id='l',staff_numbers=(2,))))
    p = N(id='P',name='Piano',clefs=('treble-clef','bass-clef'),fifths=-1,meter=(2,4),measures=(m,))
    xml = '''<score-partwise version="4.0"><part-list><score-part id="P"><part-name>Piano</part-name></score-part></part-list><part id="P"><measure number="1"><attributes><divisions>2</divisions><key><fifths>-1</fifths></key><time><beats>2</beats><beat-type>4</beat-type></time><staves>2</staves><clef number="1"><sign>G</sign><line>2</line></clef><clef number="2"><sign>F</sign><line>4</line></clef></attributes>
    <note><grace slash="yes"/><pitch><step>D</step><octave>4</octave></pitch><voice>u</voice><type>eighth</type><staff>1</staff></note>
    <note><pitch><step>C</step><octave>4</octave></pitch><duration>2</duration><voice>u</voice><type>quarter</type><staff>1</staff></note>
    <note><chord/><pitch><step>E</step><octave>4</octave></pitch><duration>2</duration><voice>u</voice><type>quarter</type><staff>1</staff></note>
    <note><rest/><duration>2</duration><voice>u</voice><type>quarter</type><staff>1</staff></note>
    <backup><duration>4</duration></backup>
    <note><pitch><step>G</step><alter>-1</alter><octave>3</octave></pitch><duration>4</duration><voice>l</voice><type>half</type><accidental>flat</accidental><staff>2</staff></note>
    </measure></part></score-partwise>'''
    return p, xml


class ExportGuardTests(unittest.TestCase):
    def test_exact_synthetic_roundtrip(self):
        p, xml = fixture()
        verify_native_musicxml(xml, (p,))

    def test_reject_omitted_staff_and_unknown_voice_staff(self):
        p, _ = fixture()
        m = p.measures[0]
        m.events = m.events[:2]
        m.voices = m.voices[:1]
        with self.assertRaisesRegex(ValueError, 'declared staff missing'):
            validate_export_source_matrix((p,))
        p, _ = fixture()
        p.measures[0].voices[0].staff_numbers = (1,3)
        with self.assertRaisesRegex(ValueError, 'unknown staff'):
            validate_export_source_matrix((p,))

    def test_reject_repeated_and_reordered_physical_bars(self):
        p, _ = fixture()
        import copy
        m = copy.deepcopy(p.measures[0]); m.number = '2'
        p.measures += (m,)
        with self.assertRaisesRegex(ValueError, 'reused or out of order'):
            validate_export_source_matrix((p,))
        for e in m.events + m.graces: e.source.measure = 1
        with self.assertRaisesRegex(ValueError, 'duplicate source event member'):
            validate_export_source_matrix((p,))
        for e in m.events + m.graces:
            for h in e.source.heads: h.id += 100
            if e.source.rest_id is not None: e.source.rest_id += 100
        validate_export_source_matrix((p,))
        p.measures = p.measures[::-1]
        with self.assertRaisesRegex(ValueError, 'reused or out of order'):
            validate_export_source_matrix((p,))

    def test_cross_part_physical_measure_alignment(self):
        import copy
        p, _ = fixture(); q = copy.deepcopy(p); q.id = 'Q'
        with self.assertRaisesRegex(ValueError, 'multiple owners'):
            validate_export_source_matrix((p,q))
        for e in q.measures[0].events + q.measures[0].graces: e.binding.staff += 2
        with self.assertRaisesRegex(ValueError, 'duplicate source event member'):
            validate_export_source_matrix((p,q))
        for e in q.measures[0].events + q.measures[0].graces:
            for h in e.source.heads: h.id += 100
            if e.source.rest_id is not None: e.source.rest_id += 100
        validate_export_source_matrix((p,q))
        for e in q.measures[0].events + q.measures[0].graces: e.source.measure = 1
        with self.assertRaisesRegex(ValueError, 'not aligned'):
            validate_export_source_matrix((p,q))

    def test_forward_staff_alias_within_part(self):
        p, _ = fixture()
        p.measures[0].events[2].binding.staff = 0
        with self.assertRaisesRegex(ValueError, "multiple owners"):
            validate_export_source_matrix((p,))

    def test_reverse_staff_alias_guard(self):
        p, _ = fixture()
        p.measures[0].events[1].binding.staff = 3
        with self.assertRaisesRegex(ValueError, 'aliases'):
            validate_export_source_matrix((p,))

    def test_pitch_rest_and_staff_mutations(self):
        p, xml = fixture()
        for x in (xml.replace('<step>C</step>','<step>A</step>'),
                  xml.replace('<rest/>','<pitch><step>C</step><octave>4</octave></pitch>'),
                  xml.replace('<staff>2</staff>','<staff>1</staff>'),
                  xml.replace('<voice>l</voice>','<voice>u</voice>'),
                  xml.replace('<accidental>flat</accidental>',''),
                  xml.replace('<alter>-1</alter>','<alter>0</alter>')):
            with self.subTest(x=x[-160:]), self.assertRaises(ValueError):
                verify_native_musicxml(x,(p,))

    def test_bad_chord_and_timing_mutations(self):
        p, xml = fixture()
        for x in (xml.replace('<chord/>',''),
                  xml.replace('<backup><duration>4</duration>','<backup><duration>2</duration>'),
                  xml.replace('<type>half</type>','<type>quarter</type>'),
                  xml.replace('<divisions>2</divisions>','<divisions>4</divisions>'),
                  xml.replace('<grace slash="yes"/>','<grace slash="no"/>')):
            with self.assertRaises(ValueError): verify_native_musicxml(x,(p,))

    def test_context_and_matrix_mutations(self):
        p, xml = fixture()
        for x in (xml.replace('<fifths>-1</fifths>','<fifths>0</fifths>'),
                  xml.replace('<sign>F</sign>','<sign>G</sign>'),
                  xml.replace('<measure number="1">','<measure number="2">'),
                  xml.replace('<part id="P">','<part id="Q">')):
            with self.assertRaises(ValueError): verify_native_musicxml(x,(p,))

    def test_whole_measure_rest_in_odd_meter(self):
        p, xml = fixture()
        p.clefs = ('treble-clef',); p.meter = (3,4)
        m = p.measures[0]; m.events = (event(1,0,'u',0,3,whole=True),)
        m.graces = (); m.voices = (N(id='u',staff_numbers=(1,)),)
        root=ET.fromstring(xml); mm=root.find('part/measure'); a=mm.find('attributes')
        a.find('time/beats').text='3'; a.find('staves').text='1'; a.remove(a.findall('clef')[1])
        for child in list(mm)[1:]: mm.remove(child)
        mm.append(ET.fromstring('<note><rest measure="yes"/><duration>6</duration><voice>u</voice><staff>1</staff></note>'))
        verify_native_musicxml(ET.tostring(root),(p,))

    def test_mxl_payload_and_container_integrity(self):
        import io, zipfile
        p, xml = fixture(); xml = xml.encode()
        verify_native_musicxml(xml, (p,))
        container = b'<container><rootfiles><rootfile full-path="score.musicxml" media-type="application/vnd.recordare.musicxml+xml"/></rootfiles></container>'
        def make(payload=xml, root=container, compression=zipfile.ZIP_STORED):
            f = io.BytesIO()
            with zipfile.ZipFile(f,'w') as z:
                z.writestr('mimetype','application/vnd.recordare.musicxml',compress_type=compression)
                z.writestr('META-INF/container.xml',root)
                z.writestr('score.musicxml',payload)
            return f.getvalue()
        verify_native_mxl(make(),xml)
        for data in (make(payload=b'<score-partwise/>'),make(root=container.replace(b'score.musicxml',b'other.xml')),
                     make(compression=zipfile.ZIP_DEFLATED)):
            with self.assertRaises(ValueError): verify_native_mxl(data,xml)


if __name__ == '__main__':
    unittest.main()


class IndependentProjectionTests(unittest.TestCase):
    def test_extra_unmapped_source_voice_cannot_disappear(self):
        p, xml = fixture(); m = p.measures[0]
        m.events += (event(1,0,'unmapped',0,1,(20,),(('A',0,4),)),)
        with self.assertRaisesRegex(ValueError,'outside declared voice'):
            verify_native_musicxml(xml,(p,))

    def test_orphan_grace_cannot_disappear(self):
        p, xml = fixture(); m = p.measures[0]
        m.graces += (event(1,0,'u',0,0,(20,),(('A',0,4),),
                          grace=N(anchor='missing',slash=True,written_duration=F(1,2))),)
        with self.assertRaisesRegex(ValueError,'unresolved grace anchor'):
            verify_native_musicxml(xml,(p,))

    def test_zip_cannot_drop_unresolved_source_head(self):
        p, xml = fixture(); m = p.measures[0]
        m.events[0].source.heads += (N(id=20,explicit_accidental=None),)
        with self.assertRaisesRegex(ValueError,'incomplete source pitch'):
            verify_native_musicxml(xml,(p,))

    def test_duplicate_physical_member_cannot_be_serialized(self):
        p, xml = fixture(); m = p.measures[0]
        m.events[2].source.heads[0].id = 1
        with self.assertRaisesRegex(ValueError,'duplicate source event member'):
            verify_native_musicxml(xml,(p,))


class StrictGeneratedGrammarTests(unittest.TestCase):
    def test_ignored_playback_semantics_are_rejected(self):
        p, xml = fixture()
        for old, new in (
                ('<note><pitch>', '<note attack="1"><pitch>'),
                ('<grace slash="yes"/>', '<grace slash="yes" make-time="1"/>'),
                ('</attributes>', '<transpose><chromatic>2</chromatic></transpose></attributes>'),
                ('<sign>G</sign>', '<sign>G</sign><clef-octave-change>1</clef-octave-change>')):
            with self.subTest(new=new), self.assertRaises(ValueError):
                self.assertNotEqual(xml, xml.replace(old,new))
                verify_native_musicxml(xml.replace(old,new), (p,))

    def test_duplicate_fields_and_wrong_order_are_rejected(self):
        p, xml = fixture()
        for old, new in (
                ('<voice>u</voice>', '<voice>u</voice><voice>l</voice>'),
                ('<step>C</step>', '<step>C</step><step>D</step>'),
                ('<duration>4</duration></backup>', '<duration>4</duration><duration>2</duration></backup>'),
                ('<divisions>2</divisions>', '<divisions>2</divisions><divisions>4</divisions>'),
                ('<duration>2</duration><voice>u</voice>', '<voice>u</voice><duration>2</duration>')):
            with self.subTest(new=new), self.assertRaises(ValueError):
                verify_native_musicxml(xml.replace(old,new), (p,))

    def test_page_local_member_ids_can_repeat_on_distinct_pages(self):
        import copy
        p, _ = fixture(); m = copy.deepcopy(p.measures[0]); m.number = '2'
        for e in m.events + m.graces:
            e.source.page = e.binding.page = 2
        p.measures += (m,)
        validate_export_source_matrix((p,))


class StrictScoreEnvelopeTests(unittest.TestCase):
    def test_optional_title_and_exact_part_envelope(self):
        p, xml = fixture()
        verify_native_musicxml(xml.replace('<part-list>','<movement-title>Original fixture</movement-title><part-list>'),(p,))
        mutations=(('version="4.0"','version="3.1"'),
                   ('<part-list>','<defaults/><part-list>'),
                   ('<part-list>','<part-list><part-group number="1" type="start"/>'),
                   ('</part-name>','</part-name><score-instrument id="I"><instrument-name>Other</instrument-name></score-instrument>'),
                   ('</part-name>','</part-name><part-name>Other</part-name>'),
                   ('</part-name>','</part-name><midi-instrument id="I"><midi-channel>1</midi-channel></midi-instrument>'),
                   ('<part id="P">','<part id="P" extra="yes">'),
                   ('<measure number="1">','<measure number="1" implicit="yes">'),
                   ('</measure>','</measure><unmodeled/>'))
        for before,after in mutations:
            with self.subTest(after=after):
                self.assertIn(before,xml)
                with self.assertRaises(ValueError):verify_native_musicxml(xml.replace(before,after,1),(p,))
