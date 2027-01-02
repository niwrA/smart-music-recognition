import unittest
from dataclasses import replace
from smart_music_recognition.native_layout import *
from smart_music_recognition.vector_evidence import *
from smart_music_recognition.vector_notes import PlacedHead,PositionEvidence
from test_glyph_relations import gm
from test_vector_evidence import h,v

def fixture(top=(20,60,106,144,200,238),labels=True):
    rules=[h(y,i*5+j) for i,t in enumerate(top) for j,y in enumerate(range(t,t+17,4))]
    rules.append(v(20,top[0],top[-1]+16,100))
    for k,x in enumerate((90,160,280)):
        for i,j in ((0,1),(2,3),(4,5)):
            rules.append(v(x,top[i],top[j]+16,200+k*10+i))
    staves=detect_vector_staffs(rules,300)
    names=[('Vln I',20,36),('Vln II',60,76),('Bandoneon',106,160),('Piano',200,254)]
    texts=tuple(MarginLabel(n,(1,(a+b)/2-2,15,(a+b)/2+2),f'l{i}') for i,(n,a,b) in enumerate(names)) if labels else ()
    return rules,staves,texts

class NativeLayoutTests(unittest.TestCase):
    def test_group_barlines_do_not_merge_named_instruments(self):
        r,s,l=fixture()
        # A long stem should not add a measure to this grid.
        r.append(v(110,20,36,999))
        ls=analyze_native_layout(r,s,l,page=1)
        self.assertEqual(len(ls),1)
        a=ls[0];self.assertEqual(a.status,"labeled-candidate")
        self.assertEqual([p.staffs for p in a.parts],[(0,),(1,),(2,3),(4,5)])
        self.assertEqual(a.boundaries,(20,90,160,280))
        self.assertEqual(len(layout_bar_boundaries(a,r)),4)
        own=bind_layout(a,part_ids=('V1','V2','B','P'),expected_labels=(('Vln I',),('Vln II',),('Bandoneon',),('Piano',)))
        self.assertEqual([(x.staff,x.part_id,x.part_staff) for x in own.bindings],
                         [(0,'V1',1),(1,'V2',1),(2,'B',1),(3,'B',2),(4,'P',1),(5,'P',2)])
        with self.assertRaises(ValueError):bind_layout(a,part_ids=('V1','V2','P','B'),expected_labels=(('Vln I',),('Vln II',),('Piano',),('Bandoneon',)))
        self.assertEqual([x[3] for x in physical_measure_ordinals((a,replace(a,page=2)))],list(range(1,7)))
        with self.assertRaises(ValueError):physical_measure_ordinals((a,replace(a,page=3)))
    def test_missing_label_does_not_shift_ownership(self):
        r,s,l=fixture();a=analyze_native_layout(r,s,l[:-1],page=1)[0]
        self.assertEqual(a.status,"unresolved-parts");self.assertFalse(a.parts)
        with self.assertRaises(ValueError):bind_layout(a,part_ids=('V1','V2','B','P'))
    def test_anonymous_pairs_and_double_end_bar(self):
        r=[h(y,i) for i,y in enumerate((20,24,28,32,36,60,64,68,72,76,120,124,128,132,136,160,164,168,172,176))]
        for k,(a,b) in enumerate(((20,76),(120,176))):
            for j,x in enumerate((20,100,276,279)):r.append(v(x,a,b,100+k*10+j))
        s=detect_vector_staffs(r,300);ls=analyze_native_layout(r,s,(),page=1)
        self.assertEqual([x.status for x in ls],["anonymous-candidate"]*2)
        self.assertEqual([x.boundaries for x in ls],[(20,100,277.5)]*2)
    def test_head_inventory_retains_cross_part_ambiguity(self):
        r,s,l=fixture();a=analyze_native_layout(r,s,l,page=2)[0]
        own=bind_layout(a,part_ids=('V1','V2','B','P'))
        def pos(i,m=1):return PositionEvidence(i,0,0,(),None,m,())
        def head(i,*ps):return PlacedHead(gm(i,'notehead.filled',(100,120,104,124)),ps)
        rows=inventory_head_ownership((head(1,pos(2),pos(3)),head(2,pos(3),pos(4)),head(3,pos(4),pos(4,2)),head(4)),own)
        self.assertEqual([x.part_id for x in rows],['B',None,None,None])
        self.assertEqual(rows[1].candidate_parts,('B','P'))

    def test_candidate_count_disagreement_not_a_migration_claim(self):
        from smart_music_recognition.native_parity import compare_head_counts
        keys={("B",1):3,("P",1):2}
        ref={("B",1):2,("P",1):3}
        result=compare_head_counts(keys,ref,aligned_measures=(1,),part_ids=("B","P"),unresolved_source_heads=1)
        self.assertEqual(result.possible_cross_part_measures,("1",))
        self.assertEqual(result.unresolved_source_heads,1)
        self.assertEqual([x.reference_minus_observed for x in result.comparisons],[-1,1])
        with self.assertRaises(ValueError):compare_head_counts({("B",1):3},ref,aligned_measures=(1,),part_ids=("B","P"),unresolved_source_heads=0)
    def test_equal_counts_can_hide_cross_part_pitch_disagreements(self):
        from smart_music_recognition.native_parity import screen_written_pitch_migrations
        a={("B",1):{("C",4):1},("P",1):{("G",4):1}}
        b={("B",1):{("G",4):1},("P",1):{("C",4):1}}
        r=screen_written_pitch_migrations(a,b,aligned_measures=(1,),part_ids=("B","P"))
        self.assertEqual([(x.source_part,x.reference_part,x.overlap_heads) for x in r],[("B","P",1),("P","B",1)])
    def test_alignment_uses_physical_order_not_reference_labels(self):
        r,s,l=fixture();a=analyze_native_layout(r,s,l,page=1)[0]
        m=align_reference_ordinals((a,),{"P":("0","1","2"),"B":("1","2","3")},alignment_basis="independent structural anchor")
        self.assertEqual(m["P"],((1,"0"),(2,"1"),(3,"2")))
        with self.assertRaises(ValueError):align_reference_ordinals((a,),{"P":("1","2")},alignment_basis="not complete")
    def test_frozen_profile_transfer_refuses_reordering_or_missing_label(self):
        r,s,l=fixture();a=analyze_native_layout(r,s,l,page=1)[0]
        ids=('V1','V2','B','P')
        p=FrozenPartProfile(a,part_ids=ids,additional_aliases={'B':('Band.',),'P':('Pno',)})
        b=replace(a,page=2,parts=tuple(replace(g,label=replace(g.label,text={'Bandoneon':'Band.','Piano':'Pno'}.get(g.label.text,g.label.text))) for g in a.parts))
        self.assertEqual(p.bind(b).bindings[-1].part_id,'P')
        with self.assertRaises(ValueError):p.bind(replace(b,parts=b.parts[:2]+(b.parts[3],b.parts[2])))
        with self.assertRaises(ValueError):FrozenPartProfile(a,part_ids=ids,additional_aliases={'B':('Piano',)})
