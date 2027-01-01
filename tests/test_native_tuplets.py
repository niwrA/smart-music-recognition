import unittest
from dataclasses import replace
from fractions import Fraction as F
from test_glyph_relations import gm,staff,place,DOC
from test_vector_rhythm import band
from smart_music_recognition.vector_evidence import Rule
from smart_music_recognition.vector_rhythm import find_vector_beams
from smart_music_recognition.native_events import assemble_native_events
from smart_music_recognition.native_measure_scopes import MeasureScope
from smart_music_recognition.native_tuplets import read_native_beam_tuplets


class NativeTupletTests(unittest.TestCase):
    def fixture(self):
        hs=place([gm(i,'notehead.filled',(x-12,36,x,44)) for i,x in enumerate((30,60,90),1)],
                 [Rule(x,10,x,40,str(x),.6) for x in (30,60,90)])
        beams=find_vector_beams([band(10,30,10,90,10)],hs,[staff()],page=2)
        events=assemble_native_events(hs,beams=beams,page=2)
        bs=tuple(replace(b,measure=0) for b in beams)
        events=replace(events,events=tuple(replace(e,measure=0) for e in events.events))
        mark=replace(gm(20,'tuplet.number',(57,1,63,8)),alternatives=(('tuplet.number',.01,1,4),))
        s=MeasureScope(2,0,'P',(0,),0,(0,0,120,100),(),())
        return dict(marks=(mark,),beams=bs,event_read=events,scopes=(s,),staves=(staff(),),document=DOC,page=2,
                    reviewed_digits={(1,4):3},normal_options={3:(2,4)})
    def test_positive_beam_and_digit(self):
        a=self.fixture();r=read_native_beam_tuplets(**a)[0]
        self.assertEqual(r.status,'unique-placement');self.assertEqual(r.preferred.heads,(1,2,3))
        self.assertIn(F(1,2),r.preferred.written_options)
        self.assertEqual(r.reviewed_group(2,reference='reviewed').normal,2)
        with self.assertRaises(ValueError):r.reviewed_group(1,reference='reviewed')
    def test_no_ratio_or_digit_inference(self):
        a=self.fixture();r=read_native_beam_tuplets(**(a|{'reviewed_digits':{}}))[0];self.assertEqual(r.status,'unresolved-digit')
        r=read_native_beam_tuplets(**(a|{'normal_options':{}}))[0];self.assertIsNotNone(r.preferred)
        with self.assertRaises(ValueError):r.reviewed_group(2,reference='meter guess')
    def test_positive_position_and_membership_required(self):
        a=self.fixture();m=a['marks'][0]
        for bad in (replace(m,box=(100,1,106,8)),replace(m,box=(57,22,63,29))):
            self.assertEqual(read_native_beam_tuplets(**(a|{'marks':(bad,)}))[0].status,'unresolved-placement')
        e=a['event_read'];self.assertEqual(read_native_beam_tuplets(**(a|{'event_read':replace(e,events=e.events[:2])}))[0].status,'unresolved-placement')
        self.assertEqual(read_native_beam_tuplets(**(a|{'scopes':(replace(a['scopes'][0],staffs=(1,)),)}))[0].status,'unresolved-placement')
    def test_competing_numerals(self):
        a=self.fixture();m=replace(gm(21,'tuplet.number',(57,1,63,8)),alternatives=a['marks'][0].alternatives)
        r=read_native_beam_tuplets(**(a|{'marks':a['marks']+(m,)}))
        self.assertEqual([x.status for x in r],['competing-numerals','competing-numerals'])

class BracketTests(unittest.TestCase):
    def test_two_filled_bracket_halves(self):
        from smart_music_recognition.vector_shapes import PaintedPath
        from smart_music_recognition.native_tuplets import bracket_half,propose_native_tuplet_brackets
        def path(i,pts):return PaintedPath(2,i,tuple(('m' if j==0 else 'l',(q,)) for j,q in enumerate(pts))+(('h',()),),'nonzero')
        a=path(51,((17,0),(55,0),(55,1),(18,1),(18,7),(17,7)))
        b=path(52,((82,0),(65,0),(65,1),(81,1),(81,7),(82,7)))
        self.assertEqual(bracket_half(a,10).side,'left');self.assertEqual(bracket_half(b,10).side,'right')
        f=NativeTupletTests().fixture();mark=replace(f['marks'][0],box=(57,-3,63,4));scope=replace(f['scopes'][0],region=(0,-20,120,100))
        r=propose_native_tuplet_brackets(mark,(a,b),f['event_read'],(scope,),f['staves'],actual=3,normal_options=(2,),document=DOC,page=2)
        self.assertEqual(len(r),1);self.assertEqual(r[0].event_glyphs,(1,2,3));self.assertEqual(r[0].halves,(51,52))
        group=r[0].reviewed_group(2,F(1,2),(F(1,2),)*3,reference='source reviewed')
        self.assertTrue(group.bracket);self.assertEqual(group.unit,F(1,2))
        with self.assertRaises(ValueError):r[0].reviewed_group(2,F(1,4),(F(1,2),)*3,reference='invalid unit')
        self.assertEqual(propose_native_tuplet_brackets(mark,(a,),f['event_read'],(scope,),f['staves'],actual=3,normal_options=(2,),document=DOC,page=2),())

    def test_rest_endpoint_and_full_glyph_edge(self):
        from smart_music_recognition.vector_shapes import PaintedPath
        from smart_music_recognition.native_tuplets import propose_native_tuplet_brackets,exclusive_bracket_placements
        from smart_music_recognition.native_rests import read_native_rests,RestInterval
        def path(i,pts):
            return PaintedPath(2,i,tuple(('m' if j==0 else 'l',(q,)) for j,q in enumerate(pts))+(('h',()),),'nonzero')
        a=path(51,((17,0),(55,0),(55,1),(18,1),(18,7),(17,7)))
        b=path(52,((97,0),(65,0),(65,1),(96,1),(96,7),(97,7)))
        f=NativeTupletTests().fixture();mark=replace(f['marks'][0],box=(57,-3,63,4));scope=replace(f['scopes'][0],region=(0,-20,120,100))
        rest=gm(40,'rest.quarter',(18,24,28,40))
        rest_read=read_native_rests((rest,),f['staves'],{0:(RestInterval(10,110,0,'fixture'),)},page=2)
        ev=replace(f['event_read'],events=f['event_read'].events[1:])
        kw=dict(actual=3,normal_options=(2,4),document=DOC,page=2,rest_read=rest_read)
        # Native events report the left head edge, not its entire footprint.
        m=gm(3,'notehead.filled',(78,36,90,44))
        self.assertEqual(propose_native_tuplet_brackets(mark,(a,b),ev,(scope,),f['staves'],**kw),())
        out=propose_native_tuplet_brackets(mark,(a,b),ev,(scope,),f['staves'],member_matches=(m,),**kw)
        self.assertEqual(len(out),1);self.assertEqual(out[0].event_glyphs,(40,2,3))
        self.assertEqual(exclusive_bracket_placements((out,)),out)
        self.assertEqual(exclusive_bracket_placements((out,(replace(out[0],numeral=21),))),())

    def test_mixed_direction_requires_full_inward_glyphs(self):
        from smart_music_recognition.vector_shapes import PaintedPath
        from smart_music_recognition.native_tuplets import propose_native_tuplet_brackets
        def path(i,pts):
            return PaintedPath(2,i,tuple(('m' if j==0 else 'l',(q,)) for j,q in enumerate(pts))+(('h',()),),'nonzero')
        a=path(51,((17,0),(55,0),(55,1),(18,1),(18,7),(17,7)))
        b=path(52,((92,0),(65,0),(65,1),(91,1),(91,7),(92,7)))
        f=NativeTupletTests().fixture();mark=replace(f['marks'][0],box=(57,-3,63,4));scope=replace(f['scopes'][0],region=(0,-20,120,100))
        ev=replace(f['event_read'],events=(*f['event_read'].events[:2],replace(f['event_read'].events[-1],direction='down')))
        boxes=tuple(gm(i,'notehead.filled',(x-12,36,x,44)) for i,x in enumerate((30,60,90),1))
        def run(ms):return propose_native_tuplet_brackets(mark,(a,b),ev,(scope,),f['staves'],actual=3,normal_options=(2,),document=DOC,page=2,member_matches=ms)
        self.assertEqual(len(run(boxes)),1)
        self.assertEqual(run(boxes[:-1]),())
        self.assertEqual(run((*boxes[:-1],replace(boxes[-1],box=(78,-8,90,-1)))),())

    def test_explicit_competing_voice_subset_requires_coincident_opposing_stem(self):
        from smart_music_recognition.vector_shapes import PaintedPath
        from smart_music_recognition.native_tuplets import propose_native_tuplet_brackets
        def path(i,pts):
            return PaintedPath(2,i,tuple(('m' if j==0 else 'l',(q,)) for j,q in enumerate(pts))+(('h',()),),'nonzero')
        a=path(51,((17,0),(55,0),(55,1),(18,1),(18,7),(17,7)))
        b=path(52,((92,0),(65,0),(65,1),(91,1),(91,7),(92,7)))
        f=NativeTupletTests().fixture();mark=replace(f['marks'][0],box=(57,-3,63,4));scope=replace(f['scopes'][0],region=(0,-20,120,100))
        original=f['event_read'];e=original.events[0]
        other=replace(e,heads=(replace(e.heads[0],id=41),),stem='opposed',direction='down')
        boxes=tuple(gm(i,'notehead.filled',(x-12,36,x,44)) for i,x in enumerate((30,60,90),1))
        def run(extra,allow):
            ev=replace(original,events=original.events+(extra,))
            return propose_native_tuplet_brackets(mark,(a,b),ev,(scope,),f['staves'],actual=3,normal_options=(2,),document=DOC,page=2,member_matches=boxes,allow_voice_subset=allow)
        self.assertEqual(run(other,False),())
        out=run(other,True)
        self.assertEqual(len(out),1);self.assertEqual(out[0].event_glyphs,(1,2,3))
        self.assertFalse(any(p.event_glyphs==(1,2,3) for p in run(replace(other,x=other.x+10),True)))
