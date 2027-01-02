"""Original synthetic opening-header source and peer-clock fixtures."""
import unittest
from dataclasses import replace
from fractions import Fraction as F

from test_glyph_relations import gm
from test_native_peer_clocks import fixture, add_op
from smart_music_recognition.glyph_evidence import ReviewedGlyph
from smart_music_recognition.native_pdf_inventory import PaintOperation
from smart_music_recognition.native_peer_auxiliary import PeerAttachmentSources
from smart_music_recognition.native_peer_headers import (
    propose_peer_header_roles, confirmed_header_members)
from smart_music_recognition.native_peer_clocks import review_timing_from_page
from smart_music_recognition.vector_context import ClefReference
from smart_music_recognition.vector_evidence import Rule,VectorStaff,BarBoundary
from smart_music_recognition.vector_notes import place_vector_heads


def header_fixture(*, keys=True):
    a=fixture()
    # Leave a genuine opening prefix before the first event; retain all
    # original rhythmic source IDs and inter-part attack correspondence.
    def shift(m):
        l,t,r,b=m.box; x,y=m.occurrence.origin
        return replace(m,box=(l+60,t,r+60,b),
                       occurrence=replace(m.occurrence,origin=(x+60,y)))
    mby={m.operation_id:shift(m) for m in a['matches']}
    ev=tuple(replace(e,x=e.x+60) for e in a['event_read'].events)
    a['event_read']=replace(a['event_read'],events=ev)
    a['scopes']=tuple(replace(s,region=(0,s.region[1],200,s.region[3])) for s in a['scopes'])
    a['target_scope']=a['scopes'][0]
    a['results']=tuple((s.id,replace(r,region=s.region)) for s,(_,r) in zip(a['scopes'],a['results']))
    staves=[];rules=[]
    for i in range(3):
        top=100*i+34
        lines=tuple(Rule(0,top+j*10,200,top+j*10,f'staff-{i}-{j}',.5) for j in range(5))
        staves.append(VectorStaff(0,200,lines,10));rules.extend(lines)
        g=gm(700+i,'clef.g',(5,top-9,16,top+46),(5,top+20))
        g=replace(g,alternatives=(('clef.g',0.,1,99),));mby[g.operation_id]=g
        a=add_op(a,i,PaintOperation(f'clef-{i}','Tj','text',(f'glyph:{700+i}',)))
        if keys:
            k=gm(710+i,'accidental.sharp',(20,top-8,26,top+8),(20,top))
            mby[k.operation_id]=k
            a=add_op(a,i,PaintOperation(f'key-{i}','Tj','text',(f'glyph:{710+i}',)))
    for e in ev:
        l,t,r,b=mby[e.head_ids[0]].box;cy=(t+b)/2
        rules.append(Rule(r,cy-24,r,cy,e.stem,.6))
    a['matches']=tuple(mby.values())
    heads=place_vector_heads(a['matches'],rules,staves,page=2,
              boundaries={i:(BarBoundary(0,(),'left-edge'),BarBoundary(200,(),'right-edge')) for i in range(3)})
    sources=PeerAttachmentSources(tuple(heads),tuple(staves),tuple(rules))
    train=gm(99,'clef.g',(5,25,16,80),(5,54),page=1)
    ref=ClefReference.from_staff(ReviewedGlyph('clef.g',train.occurrence,10,'original earlier page',train.box),
                                 'treble-clef',staves[0])
    return a,sources,(ref,)


def roles(a, sources, refs):
    return propose_peer_header_roles(*(a[k] for k in ('scopes','event_read','rest_read','matches','placements')),
                                       sources,refs)


class OpeningHeaderClockTests(unittest.TestCase):
    def test_confirmed_clefs_and_keys_restore_peer_clocks(self):
        for keys in (False,True):
            with self.subTest(keys=keys):
                a,sources,refs=header_fixture(keys=keys)
                r=roles(a,sources,refs)
                self.assertEqual(len(r),3)
                self.assertEqual([len(q.members) for q in r],[2 if keys else 1]*3)
                self.assertEqual([len(v) for v in confirmed_header_members(r,a['results']).values()],[2 if keys else 1]*3)
                self.assertEqual(review_timing_from_page(**a).status,'unresolved')
                review=review_timing_from_page(**a,attachment_sources=sources,clef_references=refs)
                self.assertEqual(review.status,'conditional-peer-preference')
                self.assertEqual(len([p for p in review.peers if p.clock]),2)
                self.assertEqual(review.target_unexplained_operations,('target-opaque',))
                self.assertEqual(review.target.screen.paths[review.review.preferred_index].elapsed,(F(1,2),F(1),F(1)))

    def test_key_corroboration_requires_exact_atomic_replay(self):
        a,sources,refs=header_fixture()
        altered=[]
        for sid,r in a['results']:
            altered.append((sid,replace(r,accounted=tuple(x for x in r.accounted if x!='key-0'))))
        claims=confirmed_header_members(roles(a,sources,refs),altered)
        self.assertEqual([len(v) for v in claims.values()],[1,1,1])
        a['results']=tuple(altered)
        review=review_timing_from_page(**a,attachment_sources=sources,clef_references=refs)
        self.assertEqual(review.status,'unresolved')
        self.assertTrue(all(not p.clock for p in review.peers))

    def test_unknown_atom_in_header_operation_cannot_be_waived(self):
        a,sources,refs=header_fixture(keys=False)
        sid,r=a['results'][1]
        a['results']=(a['results'][0],(sid,replace(r,inventory=tuple(
            replace(op,members=op.members+('glyph:9999',)) if op.id=='clef-1' else op for op in r.inventory))),a['results'][2])
        review=review_timing_from_page(**a,attachment_sources=sources,clef_references=refs)
        self.assertEqual(review.status,'unresolved')
        self.assertEqual(review.peers[0].status,'unresolved-source-role')

    def test_competing_clef_identity_and_same_page_training_abstain(self):
        a,sources,refs=header_fixture(keys=False)
        a['matches']=tuple(replace(m,alternatives=m.alternatives+(('clef.f',.03,1,100),))
                   if m.operation_id==701 else m for m in a['matches'])
        review=review_timing_from_page(**a,attachment_sources=sources,clef_references=refs)
        self.assertEqual(review.status,'unresolved')
        self.assertEqual(review.peers[0].status,'unresolved-source-role')
        ref=refs[0]
        bad=replace(ref,reviewed=replace(ref.reviewed,occurrence=replace(ref.source,page=2)))
        with self.assertRaises(ValueError):
            review_timing_from_page(**a,attachment_sources=sources,clef_references=(bad,))

    def test_three_staves_in_two_parts_do_not_corroborate_key(self):
        a,sources,refs=header_fixture()
        target, left, right=a['scopes']
        merged=replace(left,staffs=(1,2),region=(0,100,200,300))
        a['scopes']=(target,merged)
        _,r1=a['results'][1];_,r2=a['results'][2]
        inventory=tuple({op.id:op for op in r1.inventory+r2.inventory}.values())
        r=replace(r1,region=merged.region,inventory=inventory,
                  accounted=tuple(dict.fromkeys(r1.accounted+r2.accounted)))
        a['results']=(a['results'][0],(merged.id,r))
        self.assertEqual([len(q.members) for q in roles(a,sources,refs)],[1,1,1])

    def test_clef_and_key_in_same_text_operation_remain_atomic(self):
        a,sources,refs=header_fixture()
        sid,r=a['results'][1]
        grouped=PaintOperation('grouped-header','TJ','text',('glyph:701','glyph:711'))
        r=replace(r,inventory=tuple(x for x in r.inventory if x.id not in ('clef-1','key-1'))+(grouped,),
                  accounted=tuple(x for x in r.accounted if x not in ('clef-1','key-1'))+(grouped.id,))
        a['results']=(a['results'][0],(sid,r),a['results'][2])
        roles0=roles(a,sources,refs)
        self.assertEqual(confirmed_header_members(roles0,a['results'])[sid],{'glyph:701','glyph:711'})
        t,rt=a['results'][0]
        changed=((t,replace(rt,accounted=tuple(x for x in rt.accounted if x!='key-0'))), *a['results'][1:])
        self.assertEqual(confirmed_header_members(roles0,changed)[sid],set())

    def test_key_attached_as_event_accidental_remains_competing(self):
        a,sources,refs=header_fixture()
        events=a['event_read'].events
        e=next(e for e in events if e.staff==1)
        rival=replace(e,heads=(replace(e.heads[0],accidental_sources=(711,)),))
        a['event_read']=replace(a['event_read'],events=tuple(rival if v==e else v for v in events))
        r=roles(a,sources,refs)
        self.assertTrue(all(len(v)==1 for v in confirmed_header_members(r,a['results']).values()))

if __name__=='__main__':
    unittest.main()
