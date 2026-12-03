"""Package and verify an empirical model against its exact dataset before manual distribution."""
import argparse,base64,sys
from pathlib import Path
from archive import LOCAL,require,decode,encode,digest,MAX_JSON
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"ml"))
from evaluate_model import verify
def package(raw,rows):
    require(0<len(raw)<=MAX_JSON,"model too large")
    model=decode(raw);metrics=verify(model,rows)
    return {"schema_version":1,"kind":"vgc_model_package","sha256":digest(raw),
            "model_base64":base64.b64encode(raw).decode("ascii"),"verified_metrics":metrics,
            "note":"Checksum and reproduced metrics, not signature or proof of quality."}
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--model",type=Path,required=True);p.add_argument("--rows",type=Path,required=True);p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    require(a.output.resolve().is_relative_to(LOCAL.resolve()),"local output required")
    result=package(a.model.read_bytes(),a.rows.read_bytes())
    with a.output.open("x",encoding="utf-8") as out:out.write(encode(result))
if __name__=="__main__":main()
