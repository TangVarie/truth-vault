# #130 把 16 张 mapping 的 评估中 映成了新档位 评估中, 而 onboarder/vocab.py 的 TIERS 和
# schemas/controlled_vocab_v0_2.json 还是 9 值 —— onboarder 用同一个校验器起草 / 校验
# mapping, 会把按新模板生成的每一张都判成 error, 而库的 CHECK 早已接受这个值。
# 之前没有任何 CI 步骤拿 validate_mapping 过一遍已上线的 mapping, 所以漂了也没人知道。
import glob, sys, yaml
from onboarder import vocab as ov
files = sorted(glob.glob("mappings/*.yaml"))
bad = []
for f in files:
    res = ov.validate_mapping(yaml.safe_load(open(f, encoding="utf-8")), columns=None)
    if res["errors"]:
        bad.append(f"{f}: " + "; ".join(res["errors"]))
if bad:
    sys.exit("mapping 与 onboarder 词表漂移(改了 mapping 的取值要同步 onboarder/vocab.py + "
             "schemas/controlled_vocab_v0_2.json + docs/05 §对应节):\n  - " + "\n  - ".join(bad))
assert "评估中" in ov.TIERS, "onboarder TIERS 缺 评估中 —— 它是库 CHECK 里的正式档位(notes_v1_12)"
print(f"  ✓ {len(files)} 张 mapping 全部通过 onboarder 词表硬校验")
