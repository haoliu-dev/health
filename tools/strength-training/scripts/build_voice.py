"""生成力量训练跟练页语音：与体态跟练相同的 Qwen3-TTS 克隆女声（Base 模型 + narrator_ref.wav）。
用法（需在沙箱外运行，MLX 要用 GPU）：
  ~/projects/videoMaker/tools/tts/.venv/bin/python scripts/build_voice.py
只合成 voice/ 中缺少的句子（删掉某条 mp3 即重做）。数数（c01–c20）和通用提示（p00 等）直接沿用体态跟练的录音，
文件名相同即可（缺少时从 ../posture-training/voice 复制）。输出：voice/*.mp3，并以 base64 内嵌到 index.html 的 <script id="voice-data">
"""
import base64, json, os, re, shutil, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
POSTURE = HERE.parent / "posture-training" / "voice"
RV = Path.home() / "projects/remotionVideo"
REF = RV / "projects/20261205-lipoma/assets/audio/narrator_ref.wav"
REF_TEXT = "你有没有过这样的经历？嘴里冒出一个小白点，吃饭疼、说话疼，连刷牙都小心翼翼。"
TEMPO = 1.06

CN = "零一二三四五六七八九"
def cn(n): return CN[n] if n < 10 else ((CN[n // 10] if n >= 20 else "") + "十" + (CN[n % 10] if n % 10 else ""))

# 准备期要点语音：每个动作开始前播放（键 = "prep:" + 动作 id）。讲清起始姿势、发力方式、最要避免的错误和节奏；
# 朗读控制在约 25 秒内（页面按长度给 20–30 秒准备时间）。
PREP = {
 "gobletSquat": "高脚杯深蹲。双手竖着捧住一只哑铃，贴在胸前，双脚略宽于肩，脚尖稍朝外。臀部向后下坐，膝盖朝脚尖方向，蹲到大腿和地面差不多平行，再踩实地面站起来。记住：膝盖不内扣，背挺直。我来数数，下蹲两秒，站起两秒。",
 "bandSquat": "弹力带深蹲。双脚踩住弹力带中段，与肩同宽，双手把带头拉到肩前。臀部向后下坐，膝盖朝脚尖方向，蹲到舒适的深度，再踩实地面站起来。记住：膝盖不内扣，背挺直。下蹲两秒，站起两秒。",
 "dbRDL": "哑铃罗马尼亚硬拉。双手拿哑铃放在大腿前，双脚与髋同宽，膝盖微微弯曲。臀部向后推，上身前倾，哑铃贴着腿往下滑，背始终平直。大腿后侧有拉伸感时，臀部发力站起来。记住：是髋在动，不是弯腰。下放三秒，站起两秒。",
 "bandRDL": "弹力带罗马尼亚硬拉。双脚踩住弹力带中段，双手握带垂在大腿前，膝盖微微弯曲。臀部向后推，上身前倾，背始终平直。大腿后侧有拉伸感时，臀部发力站起来，站直时夹紧臀部。记住：不弯腰，不要变成深蹲。下放三秒，站起两秒。",
 "dbPress": "站姿哑铃推举。双脚与肩同宽站稳，哑铃举在肩旁，掌心朝前。收紧腹部和臀部，肋骨往下收，把哑铃推到头顶，手臂伸直，再慢慢放回肩旁。记住：不挺腰，不耸肩。推起两秒，放下两秒。",
 "bandPress": "弹力带过头推举。双脚踩住弹力带中段，双手握住带头拉到肩旁，掌心朝前。收紧腹部，肋骨往下收，把手推到头顶，再慢慢放回。记住：不挺腰，不耸肩；举过头肩膀疼，就改做俯卧撑。推起两秒，放下两秒。",
 "pushup": "俯卧撑。双手略宽于肩，手臂伸直，头到脚跟成一条直线。屈肘下放，胸口离地大约一拳，手肘和身体大约四十五度，再推起来。记住：不塌腰，不撅臀。做不到，就把手撑在床沿或桌边做。下放两秒，推起两秒。",
 "pullup": "引体向上，离心练习。踩着椅子上去，双手正握，略宽于肩，下巴过杠。肩膀下沉，收紧腹部，然后用三到五秒，慢慢放到手臂伸直，落地后重新上去。记住：要控制住，不要一下掉下来。上去三秒，慢放五秒。",
 "dbRow": "单臂哑铃划船。一只手撑在椅子或床沿上，双脚前后站稳，背放平，另一只手拿哑铃自然下垂。先把肩胛骨往后收，再把手肘贴着身体拉向髋部，停一下，慢慢放下。记住：身体不扭转，不耸肩。每组先做右手，再换左手。",
 "bandRow": "弹力带站姿划船。弹力带绕过门把手或柱子，固定在胸口高度，门要关紧。面对固定点，后退到带子拉直，膝盖微弯。先把肩胛骨往后下收，再把手肘贴着身体往后拉，拉到腰侧，慢慢放回。记住：身体不后仰，不耸肩。",
 "deadbug": "死虫。仰卧，双臂伸向天花板，髋和膝都弯成九十度抬起来。腰贴住地面，呼气时对侧的手和脚慢慢伸远，再收回来，左右交替。记住：只伸到腰不离地的范围，不要憋气。伸出两秒，收回两秒。",
 "plank": "平板支撑。前臂撑地，手肘在肩膀正下方，脚尖着地。收紧腹部和臀部，头到脚跟成一条直线，正常呼吸。记住：不塌腰，不撅臀；身体开始往下塌，就向右滑，提前结束这一组。",
}
# 通用提示：(文件 id, 页面原文, 朗读文本)。p00–p08 与体态跟练同名同句，直接复用。
PHASES = [
 ("p00", "就位", "请就位。"),
 ("p01", "保持", "开始，保持住。"),
 ("p04", "换到左侧", "换到左侧。"),
 ("p05", "换到右侧", "换到右侧。"),
 ("p07", "组间休息", "休息一下。"),
 ("p08", "今天的训练完成了", "今天的训练全部完成，辛苦了！"),
 ("s01", "准备下一组", "还有十秒，准备下一组。"),
]

items = []  # (id, 页面原文, 朗读文本)
for k, sp in PREP.items(): items.append((f"prep_{k}", f"prep:{k}", sp))
items += PHASES
for n in range(1, 21): items.append((f"c{n:02d}", str(n), cn(n) + "。"))

def main():
    out = HERE / "voice"; raw = Path(sys.argv[1]) if len(sys.argv) > 1 else out / "_raw"
    out.mkdir(exist_ok=True); raw.mkdir(parents=True, exist_ok=True)
    for i, _, _ in items:  # 与体态跟练共用的句子
        if not (out / f"{i}.mp3").exists() and re.match(r"^(c\d\d|p\d\d)$", i) and (POSTURE / f"{i}.mp3").exists():
            shutil.copy(POSTURE / f"{i}.mp3", out / f"{i}.mp3")
    todo = [(i, sp) for i, _, sp in items if not (out / f"{i}.mp3").exists()]
    spec = {"speakers": {"n": {"ref": str(REF), "ref_text": REF_TEXT}},
            "lines": [{"id": i, "speaker": "n", "text": sp} for i, sp in todo if not (raw / "raw" / f"{i}.wav").exists()]}
    if spec["lines"]:
        (raw / "spec.json").write_text(json.dumps(spec, ensure_ascii=False, indent=1))
        tts = RV / "projects/20261205-lipoma/tools/qwen_tts.py"
        subprocess.run([sys.executable, str(tts), str(raw / "spec.json"), str(raw), "raw"], check=True,
                       env={**os.environ, "HF_HUB_OFFLINE": "1"})
    # 后处理：去首尾静音、整体变速、统一响度，转 mp3
    af = ("silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.06,areverse,"
          "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.06,areverse,"
          f"atempo={TEMPO},loudnorm=I=-14:TP=-1:LRA=11")
    for i, _ in todo:
        enc = ["-ar", "24000", "-b:a", "32k"] if i.startswith("prep_") else ["-ar", "44100", "-b:a", "64k"]
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(raw / "raw" / f"{i}.wav"), "-af", af,
                        *enc, "-ac", "1", str(out / f"{i}.mp3")], check=True)
    man = {orig: f"voice/{i}.mp3" for i, orig, _ in items}
    data = {k: "data:audio/mpeg;base64," + base64.b64encode((HERE / v).read_bytes()).decode() for k, v in man.items()}
    dur = {}
    for k, v in man.items():
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(HERE / v)],
                           capture_output=True, text=True, check=True)
        dur[k] = round(float(r.stdout.strip()), 2)
    page = HERE / "index.html"
    html = page.read_text(encoding="utf-8")
    block = ("<script id=\"voice-data\">/* 自动生成：scripts/build_voice.py。页面原文 → 预合成语音 */\nwindow.VOICE = "
             + json.dumps(data, ensure_ascii=False) + ";\nwindow.VOICE_DUR = " + json.dumps(dur, ensure_ascii=False) + ";\n</script>")
    html, n = re.subn(r'<script id="voice-data">.*?</script>', lambda m: block, html, flags=re.S)
    assert n == 1, "index.html 中缺少 voice-data 占位"
    page.write_text(html, encoding="utf-8")
    print(f"共 {len(man)} 条，最长准备语音 {max(v for k, v in dur.items() if k.startswith('prep:')):.1f} 秒")

if __name__ == "__main__":
    main()
