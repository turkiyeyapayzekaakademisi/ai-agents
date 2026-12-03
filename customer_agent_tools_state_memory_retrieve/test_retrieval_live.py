"""Local integration test. Failures are reported; remaining checks continue."""
import argparse
import json
from tools import rag_retrieval_tool, text_to_sql_tool

if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('--tool', choices=['rag','sql','all'],default='all'); args=parser.parse_args()
    tests=[]
    if args.tool in ('rag','all'):
        tests += [(rag_retrieval_tool,{'query':'Yıllık izin politikası nedir?'}, lambda r: bool(r.get('results'))),
                  (rag_retrieval_tool,{'query':'Haftada kaç gün uzaktan çalışılabilir?'},lambda r: bool(r.get('results')))]
    if args.tool in ('sql','all'):
        tests += [(text_to_sql_tool,{'question':'How many customers are in Ankara?'},lambda r:r.get('rows')==[[24]]),
                  (text_to_sql_tool,{'question':'How many orders are there in total?'},lambda r:r.get('rows')==[[500]])]
    failures=0
    for tool,payload,check in tests:
        try:
            result=tool.invoke(payload)
            passed=check(result); failures+=not passed
            print('PASS' if passed else 'FAIL',tool.name,json.dumps(result,ensure_ascii=False,indent=2))
        except Exception as exc:
            failures+=1; print('ERROR',tool.name,type(exc).__name__,str(exc))
    print(f'{len(tests)-failures}/{len(tests)} passed'); raise SystemExit(int(bool(failures)))
