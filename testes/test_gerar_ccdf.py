"""Testes sintéticos; não representam medições nas placas."""
import csv
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('gerar_ccdf', ROOT/'ferramentas/gerar_ccdf.py')
analysis = importlib.util.module_from_spec(spec)
spec.loader.exec_module(analysis)


class AnalysisTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)/'entrada'
        self.folder.mkdir()
        self.summary = dict(execucao='simulado', valida=True, erros=[],
            metadados=dict(ofertas=6, aquecimento_ofertas=1, periodo_us=5000, deadline_us=3000,
                           janela_final_us=1000000, req_gpio=25, ack_gpio=26),
            integridade=dict(overflow=0, ack_inesperado=0, ofertas_perdidas_gerador=0,
                             erros_gpio_timer=0, flags=0), crc_erros=0, bytes_inesperados=0,
            respostas_observadas=4, contagens=dict(no_prazo=3, atrasada=1,
                nao_admitida_ocupado=1, sem_resposta_ao_encerrar=1))
        self.save_summary()
        self.rows = []
        for phase, index, response, state in [
                ('aquecimento',0,90000,'atrasada'),
                ('coleta',0,100,'no_prazo'), ('coleta',1,100,'no_prazo'),
                ('coleta',2,3000,'no_prazo'), ('coleta',3,3001,'atrasada'),
                ('coleta',4,None,'nao_admitida_ocupado'),
                ('coleta',5,None,'sem_resposta_ao_encerrar')]:
            self.rows.append(dict(execucao='simulado', fase=phase, indice=index,
                emissao_us=30000 if state!='nao_admitida_ocupado' else '',
                ack_us=30000+response if response is not None else '',
                resposta_us=response if response is not None else '', estado=state, falha_gerador=0))
        self.save_rows()

    def save_summary(self):
        (self.folder/'resumo.json').write_text(json.dumps(self.summary))

    def save_rows(self):
        with (self.folder/'ofertas.csv').open('w', newline='') as output:
            writer=csv.DictWriter(output, fieldnames=list(self.rows[0]))
            writer.writeheader();writer.writerows(self.rows)

    def test_ties_strict_survival_and_zero(self):
        self.assertEqual(analysis.ccdf([100,100,3000,3001]),
                         [(0,1.0),(100,.5),(3000,.25),(3001,0.0)])
        self.assertEqual(analysis.ccdf([0,0]),[(0,0.0)])
        self.assertEqual(analysis.ccdf([]),[])

    def test_warmup_late_busy_and_no_response(self):
        run=analysis.load_run(self.folder,'E1')
        self.assertEqual(run['responses'],[100,100,3000,3001])
        self.assertEqual(run['row']['taxa_global_falha'],.5)
        self.assertEqual(run['row']['fracao_respostas'],4/6)
        self.assertEqual(run['row']['mediana_us'],1550)
        self.assertEqual(run['row']['p99_us'],3001)
        self.assertEqual(run['row']['maximo_observado_us'],3001)

    def test_reject_invalid_integrity_or_counts(self):
        for modify in [lambda s:s.update(valida=False),
                       lambda s:s['integridade'].update(overflow=1),
                       lambda s:s['contagens'].update(no_prazo=4)]:
            original=json.loads(json.dumps(self.summary))
            modify(self.summary);self.save_summary()
            with self.assertRaises(ValueError):analysis.load_run(self.folder,'E1')
            self.summary=original

    def test_reject_missing_or_duplicate_rows(self):
        original=list(self.rows)
        for rows in [original[:-1],original+[original[-1]]]:
            self.rows=rows;self.save_rows()
            with self.assertRaises(ValueError):analysis.load_run(self.folder,'E1')

    def test_legacy_and_mixed_protocol_refused(self):
        import shutil
        new_folder=Path(self.temp.name)/'novo'
        shutil.copytree(self.folder,new_folder)
        self.summary['metadados'].update(periodo_us=10000,deadline_us=10000)
        self.summary['contagens'].update(no_prazo=4,atrasada=0)
        self.rows[4]['estado']='no_prazo'
        self.save_rows();self.save_summary()
        legacy=analysis.load_run(self.folder,'E1')
        self.assertEqual(legacy['meta']['deadline_us'],10000)
        self.assertEqual(legacy['row']['atrasada'],0)
        output=Path(self.temp.name)/'misturado'
        self.assertEqual(analysis.main(['--e1',str(new_folder),'--e3',str(self.folder),
                                       '--saida',str(output)]),1)
        self.assertFalse(output.exists())

    def test_reject_wrong_deadline_classification(self):
        self.rows[4]['estado']='no_prazo';self.save_rows()
        with self.assertRaises(ValueError):analysis.load_run(self.folder,'E1')

    def test_no_observed_response_is_undefined(self):
        self.summary['metadados'].update(ofertas=1,aquecimento_ofertas=0)
        self.summary['contagens']=dict(no_prazo=0,atrasada=0,nao_admitida_ocupado=0,sem_resposta_ao_encerrar=1)
        self.summary['respostas_observadas']=0;self.save_summary()
        self.rows=[dict(execucao='simulado',fase='coleta',indice=0,emissao_us=30000,
                        ack_us='',resposta_us='',estado='sem_resposta_ao_encerrar',falha_gerador=0)]
        self.save_rows()
        run=analysis.load_run(self.folder,'E1')
        self.assertEqual(run['points'],[])
        self.assertIsNone(run['row']['p99_us'])
        self.assertEqual(run['row']['taxa_global_falha'],1)

    @unittest.skipUnless(importlib.util.find_spec('matplotlib'), 'requer requisitos-analise.txt')
    def test_full_report_and_refuse_overwrite(self):
        import shutil
        folders=[]
        for case in ('E1','E2','E3','E4'):
            dest=Path(self.temp.name)/case
            shutil.copytree(self.folder,dest)
            folders.extend(['--'+case.lower(),str(dest)])
        output=Path(self.temp.name)/'graficos'
        self.assertEqual(analysis.main(folders+['--saida',str(output)]),0)
        for stem in ('ccdf_sem_carga','ccdf_com_carga'):
            for ext in ('png','pdf','svg'):
                self.assertGreater((output/(stem+'.'+ext)).stat().st_size,0)
        with (output/'estatisticas.csv').open() as f:
            rows=list(csv.DictReader(f))
        self.assertEqual([r['caso'] for r in rows],['E1','E2','E3','E4'])
        self.assertEqual([float(r['taxa_global_falha']) for r in rows],[.5]*4)
        # Nenhum arquivo existente deve ser sobrescrito.
        previous=(output/'estatisticas.csv').read_bytes()
        self.assertEqual(analysis.main(folders+['--saida',str(output)]),1)
        self.assertEqual((output/'estatisticas.csv').read_bytes(),previous)

    def test_percentile_empirical_rank(self):
        self.assertEqual(analysis.percentile([1,2,3,4],.99),4)
        self.assertIsNone(analysis.percentile([],.99))


if __name__=='__main__':
    unittest.main()
