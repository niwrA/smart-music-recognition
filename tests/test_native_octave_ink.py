import unittest
from dataclasses import replace
from types import SimpleNamespace
from smart_music_recognition.native_octave_ink import *
from smart_music_recognition.native_octave_shifts import OctaveChainRead
from smart_music_recognition.native_owned_overlap import OwnedOverlapRead,foreign_overlap_members
from smart_music_recognition.native_measure_scopes import MeasureScope,audit_source_crossings
from smart_music_recognition.native_pdf_inventory import RegionReplay,RegionRequest
from smart_music_recognition.native_coverage import CoverageAudit

class OctaveInkTests(unittest.TestCase):
    def setUp(self):
        self.seg=OctaveSegment('doc',2,0,'A',0,0,(10,),'line:1','line:2',False,-1,20,90,(1,),True)
        self.chain=OctaveChainRead(((self.seg,),),())
        self.scopes=tuple(MeasureScope(2,0,p,(i,),j,(j*50,i*60,(j+1)*50,(i+1)*60),(),())
                          for i,p in enumerate(('A','B')) for j in (0,1))
        self.n=PaintOperation('n','Tj','text',('glyph:1',))
        self.g=PaintOperation('g','Tj','text',('glyph:10',))
        self.l=PaintOperation('l','S','path',('paint:20',))
        self.h=PaintOperation('h','S','path',('paint:21',))
        self.ops=((self.n,self.l),(self.l,self.h),(self.g,self.l),(self.l,self.h))
        self.audit=CoverageAudit('complete-mask-candidate',0,0,(),(),'fixture')
        self.regions=tuple((s.id,RegionReplay('doc',2,s.region,3,ops,('n',) if self.n in ops else (),
                                            self.audit,0,1)) for s,ops in zip(self.scopes,self.ops))
        self.rules={'line:1':'paint:20','line:2':'paint:21'}
        self.claims={s.id:('glyph:1',) if i==0 else () for i,s in enumerate(self.scopes)}
        self.staves=(SimpleNamespace(spacing=10),SimpleNamespace(spacing=10))
        self.cross=audit_source_crossings(self.scopes,self.regions,structural_operation_ids=())
    def propose(self,regions=None,claims=None,scopes=None,rules=None,chain=None):
        return propose_octave_ink(scopes or self.scopes,regions or self.regions,chain or self.chain,
             rule_members=self.rules if rules is None else rules,claims=claims or self.claims,staves=self.staves)
    def test_exact_paint_and_neighbor_exclusions(self):
        ps=self.propose();self.assertEqual(len(ps),3)
        requests=tuple(RegionRequest(s.id,s.region,(),'fixture') for s in self.scopes)
        extended=extend_octave_requests(requests,ps)
        self.assertEqual(extended[2].accepted_members,('glyph:10','paint:20'))
        self.assertEqual(confirm_octave_ink(self.scopes,self.regions,ps),())
        final=tuple((i,replace(r,accounted=tuple(o.id for o in r.inventory))) for i,r in self.regions)
        proof=confirm_octave_ink(self.scopes,final,ps)
        self.assertEqual(len(proof),3)
        self.assertEqual(octave_explained_crossings(self.cross,proof),())
        read=OwnedOverlapRead((),(),proof)
        self.assertEqual(foreign_overlap_members(self.scopes[0],final[0][1],read),{'line:1','paint:20'})
        self.assertEqual(foreign_overlap_members(self.scopes[2],final[2][1],read),{'glyph:10','line:1','paint:20'})
        self.assertEqual(confirm_octave_ink(self.scopes,final,ps[1:]),())
        with self.assertRaises(ValueError):foreign_overlap_members(self.scopes[2],self.regions[2][1],read)
    def test_refuse_competing_claim_mixed_operation_and_missing_source(self):
        c=dict(self.claims);c[self.scopes[0].id]=('glyph:1','line:1')
        self.assertFalse(self.propose(claims=c))
        self.assertFalse(self.propose(rules={'line:1':'paint:20'}))
        rs=list(self.regions);i,r=rs[2]
        rs[2]=(i,replace(r,inventory=(replace(self.g,members=('glyph:10','glyph:99')),self.l)))
        self.assertFalse(self.propose(regions=tuple(rs)))
        self.assertFalse(self.propose(chain=OctaveChainRead((),(self.seg,))))
        rs=list(self.regions);i,r=rs[0];rs[0]=(i,replace(r,accounted=()))
        self.assertFalse(self.propose(regions=tuple(rs)))
