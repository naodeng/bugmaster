import json,shlex,subprocess,sys,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'scripts'))
from quality_gate import validate_coverage,validate_functional
class GateContractTests(unittest.TestCase):
    def test_missing_coverage_fails(self):
        self.assertIn('missing-unit-coverage-report',validate_coverage(None))
    def test_coverage_report_requires_an_object_totals_record(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'coverage.json'
            for document in ({"totals": None}, {"totals": []}):
                p.write_text(json.dumps(document))
                self.assertEqual(
                    validate_coverage(p), ['unit-line-coverage-report-invalid']
                )

    def test_100_percent_unit_line_coverage_threshold(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'coverage.json'
            p.write_text(json.dumps({'totals':{'covered_lines':99,'num_statements':100}}))
            self.assertEqual(validate_coverage(p), ['unit-line-coverage-below-100-percent'])
            p.write_text(json.dumps({'totals':{'covered_lines':100,'num_statements':100}}))
            self.assertEqual(validate_coverage(p), [])
            p.write_text(json.dumps({'totals':{'covered_lines':16,'num_statements':19}}))
            self.assertEqual(validate_coverage(p), ['unit-line-coverage-below-100-percent'])
            p.write_text(json.dumps({'totals':{'covered_lines':19,'num_statements':19}}))
            self.assertEqual(validate_coverage(p),[])
    def test_equal_sixty_percent_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp); ledger=p/'features.json'; matrix=p/'cases.json'
            fs=[{'id':str(i),'applicable':True,'status':'validated' if i<3 else 'planned','evidenceRefs':['e'] if i<3 else [],'oracleRef':'o' if i<3 else None,'critical':False} for i in range(5)]
            ledger.write_text(json.dumps({'frozen':True,'features':fs}));matrix.write_text(json.dumps({'cases':[]}))
            self.assertIn('functional-coverage-not-above-60-percent',validate_functional(ledger,matrix))
            fs[3]['status']='validated';fs[3]['evidenceRefs']=['e'];fs[3]['oracleRef']='o';ledger.write_text(json.dumps({'frozen':True,'features':fs}))
            self.assertNotIn('functional-coverage-not-above-60-percent',validate_functional(ledger,matrix))
    def test_core_requires_three_real_cases(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);ledger=p/'features.json';matrix=p/'cases.json'
            ledger.write_text(json.dumps({'frozen':True,'features':[{'id':'F','applicable':True,'status':'validated','evidenceRefs':['a'],'oracleRef':'o','critical':True}]}))
            matrix.write_text(json.dumps({'cases':[]}))
            self.assertIn('missing-core-edge:F',validate_functional(ledger,matrix))
            cases=[{'caseId':k,'featureId':'F','kind':k,'result':'passed','evidenceRef':'E'+k,'oracleRef':'O'} for k in ('happy','negative','edge')]
            matrix.write_text(json.dumps({'cases':cases}))
            self.assertEqual(validate_functional(ledger,matrix),[])

class WorkflowCoverageGateTests(unittest.TestCase):
    def test_contract_workflow_rejects_empty_or_incomplete_coverage(self):
        workflow=(ROOT/'.github'/'workflows'/'contract.yml').read_text(encoding='utf-8')
        coverage_steps=[
            line.strip().removeprefix('- run: ').strip()
            for line in workflow.splitlines()
            if line.strip().startswith('- run: python -c') and 'coverage.json' in line
        ]

        self.assertEqual(len(coverage_steps),1)
        command=shlex.split(coverage_steps[0])
        self.assertEqual(command[:2],['python','-c'])
        code=command[2]

        def run_gate(covered_lines,num_statements):
            with tempfile.TemporaryDirectory() as tmp:
                report=Path(tmp)/'coverage.json'
                report.write_text(json.dumps({
                    'totals':{
                        'covered_lines':covered_lines,
                        'num_statements':num_statements,
                    },
                    'files':{
                        'bugmaster_core/example.py':{
                            'missing_lines':[12] if covered_lines < num_statements else [],
                        },
                    },
                }),encoding='utf-8')
                result=subprocess.run(
                    [sys.executable,'-c',code.replace('coverage.json',str(report))],
                    cwd=ROOT,capture_output=True,text=True,
                )
                return result

        self.assertNotEqual(run_gate(99,100).returncode,0)
        self.assertEqual(run_gate(100,100).returncode,0)
        self.assertNotEqual(run_gate(18,19).returncode,0)
        self.assertEqual(run_gate(19,19).returncode,0)
        self.assertNotEqual(run_gate(100,1).returncode,0)
        self.assertNotEqual(run_gate(True,1).returncode,0)
        incomplete=run_gate(84,100)
        self.assertNotEqual(incomplete.returncode,0)
        self.assertIn("'bugmaster_core/example.py': [12]",incomplete.stderr)
        self.assertNotEqual(run_gate(0,0).returncode,0)
