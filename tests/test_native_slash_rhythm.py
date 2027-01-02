import unittest
from fractions import Fraction as F
from types import SimpleNamespace as N
from smart_music_recognition.native_slash_rhythm import screen_slash_rhythm


def fixture():
    scope=N(id='2:0:P:1',page=2,staffs=(0,),measure=1,region=(0,0,100,100),structural_rules=('bar',))
    def mark(i,label,box,origin):
        return N(operation_id=i,page=2,preferred=label,status='preferred',alternatives=(),box=box,
                 occurrence=N(key=N(document='synthetic'),origin=origin))
    heads=[mark(1,'notehead.slash',(20,20,30,40),(20,30)),mark(2,'notehead.slash',(50,20,60,40),(50,30))]
    flag=mark(3,'flag.eighth',(30,5,39,20),(30,5))
    rules=[N(source='a',x0=30,x1=30,y0=5,y1=20),N(source='b',x0=60,x1=60,y0=5,y1=20)]
    reads=[N(mark=h,preferred=N(scope_id=scope.id,staff=0,measure=1,stem=s,direction='up',x=x))
           for h,s,x in zip(heads,('a','b'),(25,55))]
    members=('glyph:1','glyph:2','glyph:3','paint:1','paint:2','paint:3')
    ops=tuple(N(id=str(i),members=(m,)) for i,m in enumerate(members))
    replay=N(page=2,document='synthetic',region=scope.region,scale=3,audit=N(eligible=True),differing_pixels=0,
             inventory=ops,accounted=tuple(o.id for o in ops),accounted_rules=('a','b','bar'))
    return dict(scope=scope,replay=replay,crossings=(),reads=reads,matches=heads+[flag],rules=rules,
                spacing=10,capacity=F(3,2),filled_slash_ids=(1,2),rule_members={'a':'paint:1','b':'paint:2','bar':'paint:3'},reference='synthetic')


class SlashRhythmTests(unittest.TestCase):
    def test_flag_and_quarter(self):
        r=screen_slash_rhythm(**fixture())
        self.assertEqual(r.status,'unique-ordinary-slash-candidate')
        self.assertEqual([(e.onset,e.duration,e.flag) for e in r.events],[(F(0),F(1,2),3),(F(1,2),F(1),None)])
        self.assertEqual(r.events[0].scope_id,'2:0:P:1')
    def test_meter_not_used_to_invent_rhythm(self):
        a=fixture(); a['capacity']=2
        self.assertEqual(screen_slash_rhythm(**a).status,'meter-mismatch')
    def test_unknown_glyph(self):
        a=fixture(); a['matches'].pop()
        self.assertEqual(screen_slash_rhythm(**a).status,'unknown-glyph')
    def test_missing_replay(self):
        a=fixture(); a['replay'].accounted=()
        self.assertEqual(screen_slash_rhythm(**a).status,'incomplete-replay')
    def test_cross_part(self):
        a=fixture(); a['crossings']=(N(scope_ids=(a['scope'].id,'foreign')),)
        self.assertEqual(screen_slash_rhythm(**a).status,'unresolved-crossing')
        a=fixture(); a['reads'][0].preferred.scope_id='foreign'
        self.assertEqual(screen_slash_rhythm(**a).status,'unresolved-slash-ownership')
    def test_missing_stem(self):
        a=fixture(); a['replay'].accounted_rules=('b','bar')
        self.assertEqual(screen_slash_rhythm(**a).status,'unresolved-stem-membership')
    def test_stem_alias_conflict(self):
        a=fixture(); a['rule_members']['b']='paint:1'
        self.assertEqual(screen_slash_rhythm(**a).status,'unresolved-stem-membership')
    def test_flag_conflict(self):
        a=fixture(); a['rules'][1].x0=a['rules'][1].x1=30
        self.assertEqual(screen_slash_rhythm(**a).status,'unresolved-flag')
    def test_no_silent_paint(self):
        a=fixture(); a['scope'].structural_rules=()
        self.assertEqual(screen_slash_rhythm(**a).status,'unexplained-source-member')
    def test_no_rhythmic_exclusion(self):
        a=fixture(); a['nonrhythmic_members']=('glyph:3',)
        self.assertEqual(screen_slash_rhythm(**a).status,'rhythmic-source-excluded')
    def test_competing_identity(self):
        a=fixture(); a['matches'][2].alternatives=(('notehead.filled',0),)
        self.assertEqual(screen_slash_rhythm(**a).status,'competing-rhythmic-identity')
    def test_dotted_not_supported(self):
        a=fixture(); a['matches'][2].preferred='dot.augmentation'
        self.assertEqual(screen_slash_rhythm(**a).status,'unexplained-source-member')
    def test_explicit_rest(self):
        a=fixture(); m=N(operation_id=4,page=2,preferred='rest.quarter',status='preferred',alternatives=(),
                        occurrence=N(key=N(document='synthetic')),box=(40,25,44,35))
        a['matches'].append(m); op=N(id='rest',members=('glyph:4',)); r=a['replay']
        r.inventory+=(op,); r.accounted+=(op.id,); a['capacity']=F(5,2)
        self.assertEqual(screen_slash_rhythm(**a).status,'unresolved-rest-membership')
        e=N(page=2,staff=0,measure=1,rest_id=4,rest_symbol='rest.quarter',heads=(),stem=None,x=40,
            rhythm=N(conflicts=(),dot_sources=(),flag_sources=(),primary_beams=(),secondary_beams=(),durations=(F(1),F(3,2))))
        a['rest_read']=N(page=2,placements=(N(mark=m,event=e,candidates=((0,1,'synthetic'),)),))
        r=screen_slash_rhythm(**a)
        self.assertEqual(r.status,'unique-ordinary-slash-candidate')
        self.assertEqual([(v.head,v.rest,v.onset,v.duration) for v in r.events],[(1,None,F(0),F(1,2)),(None,4,F(1,2),F(1)),(2,None,F(3,2),F(1))])
        e.staff=1
        self.assertEqual(screen_slash_rhythm(**a).status,'unresolved-rest-membership')
    def test_unknown_slash_family(self):
        a=fixture(); a['filled_slash_ids']=(1,)
        self.assertEqual(screen_slash_rhythm(**a).status,'unresolved-written-slash-family')
    def test_cannot_hide_unknown_paint(self):
        a=fixture(); a['nonrhythmic_members']=('paint:3',)
        with self.assertRaises(ValueError): screen_slash_rhythm(**a)
    def test_wrong_document(self):
        a=fixture(); a['matches'][2].occurrence.key.document='wrong'
        with self.assertRaises(ValueError): screen_slash_rhythm(**a)

    def test_multistaff_complete_whole_rest(self):
        a=fixture(); a['scope'].staffs=(0,1)
        m=N(operation_id=4,page=2,preferred='rest.whole',status='preferred',alternatives=(),
            occurrence=N(key=N(document='synthetic')),box=(40,65,44,70))
        a['matches'].append(m)
        r=a['replay']; op=N(id='rest',members=('glyph:4',))
        r.inventory+=(op,); r.accounted+=(op.id,)
        a['rest_read']=N(page=2,placements=(N(mark=m,event=None,candidates=((1,1,'synthetic'),),
                             reason='unresolved-whole-or-multimeasure-rest'),))
        result=screen_slash_rhythm(**a)
        self.assertEqual(result.status,'unique-ordinary-slash-candidate')
        self.assertEqual((result.events[-1].staff,result.events[-1].onset,result.events[-1].duration,
                          result.events[-1].whole_measure_rest),(1,F(0),F(3,2),True))
        a['scope'].staffs=(0,1,2)
        self.assertEqual(screen_slash_rhythm(**a).status,'unresolved-staff-membership')
        a['scope'].staffs=(0,1)
        a['rest_read'].placements[0].candidates=((0,1,'synthetic'),)
        self.assertEqual(screen_slash_rhythm(**a).status,'unresolved-rest-membership')

    def test_tuplet_cannot_be_excluded(self):
        a=fixture(); a['matches'][2].preferred='tuplet.number'
        a['nonrhythmic_members']=('glyph:3',)
        self.assertEqual(screen_slash_rhythm(**a).status,'rhythmic-source-excluded')

    def test_typed_local_text_annotation(self):
        from smart_music_recognition.native_annotations import ChordLabelCandidate
        a=fixture();a['scope'].annotation_lanes=((10,70,90,90),)
        op=N(id='text',members=('glyph:9','glyph:10'));r=a['replay']
        r.inventory+=(op,);r.accounted+=(op.id,)
        self.assertEqual(screen_slash_rhythm(**a).status,'unknown-glyph')
        label=ChordLabelCandidate(2,'synthetic',(9,10),'Am',(15,72,30,80))
        a['annotation_labels']=(label,)
        self.assertEqual(screen_slash_rhythm(**a).status,'unique-ordinary-slash-candidate')
        from dataclasses import replace
        for bad in (replace(label,document='foreign'),replace(label,box=(0,0,9,10)),
                    replace(label,glyph_ids=(9,11)),replace(label,label='not a chord')):
            a['annotation_labels']=(bad,)
            with self.assertRaises(ValueError):screen_slash_rhythm(**a)
        a['annotation_labels']=(label,label)
        with self.assertRaises(ValueError):screen_slash_rhythm(**a)
        a['annotation_labels']=(label,)
        a['matches'].append(N(operation_id=9,page=2,preferred='tuplet.number',status='preferred',
                            alternatives=(),occurrence=N(key=N(document='synthetic'))))
        self.assertEqual(screen_slash_rhythm(**a).status,'rhythmic-source-excluded')

if __name__=='__main__': unittest.main()

class MixedRhythmTests(unittest.TestCase):
    def test_pitched_source_between_slashes(self):
        from smart_music_recognition.native_events import NativeEvent,NativeHead,WrittenRhythm,NativeEventRead
        from smart_music_recognition.pitch_context import Pitch
        from smart_music_recognition.native_hybrid import from_slash_candidate,timing_rows
        a=fixture();m=N(operation_id=7,page=2,preferred='notehead.filled',status='preferred',alternatives=(),
                        occurrence=N(key=N(document='synthetic')),box=(38,25,48,35))
        a['matches'].append(m);r=a['replay'];ops=(N(id='mixedhead',members=('glyph:7',)),N(id='mixedstem',members=('paint:7',)))
        r.inventory+=ops;r.accounted+=tuple(o.id for o in ops);r.accounted_rules+=('c',)
        a['rules'].append(N(source='c',x0=48,x1=48,y0=15,y1=35));a['rule_members']['c']='paint:7';a['capacity']=F(5,2)
        e=NativeEvent(2,0,1,43,(NativeHead(7,4,Pitch('B',4,0),None,(),False),),'c','up',
                      WrittenRhythm((F(1),),(0,),'fixture',(),(),(),(),()))
        a['pitched_read']=NativeEventRead(2,(e,),(),(),())
        r.audit.reference='synthetic complete mask candidate'
        v=screen_slash_rhythm(**a)
        self.assertEqual(v.status,'unique-mixed-slash-candidate')
        self.assertEqual([x.onset for x in v.events],[F(0),F(1,2),F(3,2)])
        self.assertEqual(v.events[1].native.head_ids,e.head_ids)
        self.assertEqual(len(timing_rows(from_slash_candidate('1',a['scope'],v,pitches={7:Pitch('B',4,0)},reference='fixture'),F(5,2))[0]),3)
        a['pitched_read']=NativeEventRead(2,(e,), (7,),(),())
        self.assertEqual(screen_slash_rhythm(**a).status,'unresolved-pitched-membership')

    def test_complete_pitched_beam_group(self):
        from smart_music_recognition.native_events import NativeEvent,NativeHead,WrittenRhythm,NativeEventRead
        from smart_music_recognition.pitch_context import Pitch
        from dataclasses import replace
        a=fixture();r=a['replay'];r.audit.reference='fixture';r.accounted_rules+=('c','d')
        events=[]
        for i,x,stem in ((7,35,'c'),(8,45,'d')):
            h=N(operation_id=i,page=2,preferred='notehead.filled',status='preferred',alternatives=(),occurrence=N(key=N(document='synthetic')),box=(x-2,25,x+2,35))
            a['matches'].append(h);a['rules'].append(N(source=stem,x0=x,x1=x,y0=15,y1=35));a['rule_members'][stem]=f'paint:{i}'
            ops=(N(id=f'h{i}',members=(f'glyph:{i}',)),N(id=f's{i}',members=(f'paint:{i}',)))
            r.inventory+=ops;r.accounted+=tuple(o.id for o in ops)
            events.append(NativeEvent(2,0,1,x,(NativeHead(i,4,Pitch('B',4,0),None,(),False),),stem,'up',
                          WrittenRhythm((F(1,2),),(0,),'beam-lower-bound',(),(9,),(),(),(),((9,('c','d')),))))
        op=N(id='beam',members=('paint:9',));r.inventory+=(op,);r.accounted+=(op.id,)
        a['pitched_read']=NativeEventRead(2,tuple(events),(),(),());a['capacity']=F(5,2)
        self.assertEqual(screen_slash_rhythm(**a).status,'unique-mixed-slash-candidate')
        a['pitched_read']=replace(a['pitched_read'],events=(events[0],))
        self.assertEqual(screen_slash_rhythm(**a).status,'unresolved-mixed-beam')

class OpenSlashTests(unittest.TestCase):
    def test_open_slash_requires_positive_family_and_no_flag(self):
        from smart_music_recognition.native_hybrid import from_slash_candidate,timing_rows
        a=fixture()
        # The second source has an open head. The eighth flag still belongs
        # exclusively to the first, filled head.
        a['matches'][1].preferred='notehead.slash.open'
        a['capacity']=F(5,2)
        a['filled_slash_ids']=(1,)
        self.assertEqual(screen_slash_rhythm(**a).status,'unresolved-written-slash-family')
        a['open_slash_ids']=(2,)
        r=screen_slash_rhythm(**a)
        self.assertEqual(r.status,'unique-ordinary-slash-candidate')
        self.assertEqual([(e.duration,e.slash_open) for e in r.events],[(F(1,2),False),(F(2),True)])
        m=from_slash_candidate('1',a['scope'],r,pitches={},reference='fixture')
        self.assertTrue(timing_rows(m,F(5,2))[0][1][3].slash_open)
        a['matches'][0].preferred='notehead.slash.open';a['filled_slash_ids']=();a['open_slash_ids']=(1,2)
        self.assertEqual(screen_slash_rhythm(**a).status,'unresolved-flag')
