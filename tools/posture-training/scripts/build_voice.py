"""生成跟练页语音：与 remotionVideo 相同的 Qwen3-TTS 克隆女声（Base 模型 + narrator_ref.wav）。
用法（需在沙箱外运行，MLX 要用 GPU）：
  ~/projects/videoMaker/tools/tts/.venv/bin/python scripts/build_voice.py
只合成 voice/ 中缺少的句子（删掉某条 mp3 即重做）。输出：voice/*.mp3，并以 base64 内嵌到 index.html 的 <script id="voice-data">
"""
import json, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
RV = Path.home() / "projects/remotionVideo"
REF = RV / "projects/20261205-lipoma/assets/audio/narrator_ref.wav"
REF_TEXT = "你有没有过这样的经历？嘴里冒出一个小白点，吃饭疼、说话疼，连刷牙都小心翼翼。"
TEMPO = 1.06

CN = "零一二三四五六七八九"
def cn(n): return CN[n] if n < 10 else ((CN[n // 10] if n >= 20 else "") + "十" + (CN[n % 10] if n % 10 else ""))

# 准备期要点语音：每个动作开始前播放（键 = "prep:" + 动作 id）。
# 讲清起始姿势、关键发力点和最需要避免的错误；朗读控制在约 25 秒内（页面按长度给 20–30 秒准备时间）。
PREP = {
 "subocc": "枕下肌群放松。把两个网球装进袜子，放在后脑勺最下缘那块骨头的正下方，两球分在脊柱两侧。仰卧屈膝，全身放松。先非常小幅度地点头，再静躺。压痛不超过五分，头晕、手麻就停。",
 "pecmaj": "门框拉伸，胸大肌。手肘和肩一样高，肘弯九十度，前臂贴住门框。前后弓步站，身体整体向前移。收下巴，肋骨往下收，肩膀下沉。肩关节前面刺痛，就退回来一点。",
 "pecmin": "门框拉伸，胸小肌。手肘和肩一样高，前臂贴门框。关键是先把肩胛骨往后、往下收好，再向前移，同时胸口转向对侧。拉伸感在锁骨下方到腋前。肩头不要往前冲，手指发麻就减小幅度。",
 "uptrap": "上斜方肌拉伸。坐直，被拉一侧的手抓住椅子边，肩往下沉。头向对侧歪，耳朵找肩膀，鼻子朝正前方，不要转头。另一只手轻轻搭在头上，只加手的重量，不要拉。手臂发麻就停。",
 "levator": "肩胛提肌拉伸。被拉一侧的手抓住椅子边，肩往下沉。头先向对侧转四十五度，再低头，鼻子朝对侧腋窝。另一只手轻放在后脑，只加手的重量。拉伸感从后颈斜着到肩胛骨内上角。",
 "foam": "泡沫轴胸椎伸展。泡沫轴横放在肩胛骨下角的高度，千万不要放在腰上。双手托住后脑，手肘内收，臀部贴地，肋骨往下收。呼气时上背绕着泡沫轴向后伸，头跟着身体走。每组做完，泡沫轴往上挪一点。",
 "openbook": "侧卧开书式。侧躺，髋和膝都弯九十度，两个膝盖叠在一起，头下垫枕头，双臂向前伸直。上面的手臂画大弧打开到身后，眼睛跟着手，呼气时胸口转向天花板。膝盖始终不分开，不要硬压手臂。",
 "chintuck": "仰卧收下巴，激活颈深屈肌。仰卧屈膝，脸朝正上方。后脑勺贴着地面，向头顶方向轻轻滑，下巴向喉咙收，做出双下巴。用两个手指摸颈前，要保持柔软。后脑不离地，不咬牙，不憋气。",
 "quadneck": "四点跪收下巴。手在肩膀正下方，膝盖在髋正下方，背放平。先让头颈和背成一条直线，眼睛看双手之间的地面，轻轻收下巴。然后慢慢低头，再从颈根部卷回一条线。不要抬头看前方，不要塌腰。",
 "chinlift": "收下巴抬头，进阶版。先收好下巴，做出双下巴，再把头抬离地面一到两厘米，大约一指厚，视线看向膝盖上方。全程下巴不上翘。颈前发抖，或者下巴往前顶，就结束这一组。",
 "wallangel": "靠墙天使。脚跟离墙十厘米，膝盖微弯，后脑、上背、臀部贴墙，腰后只留一个手掌的空隙。手臂摆成W，慢慢上滑到Y，再把手肘拉向肋骨。只在能贴住墙的范围内做，不要挺腰，不要仰下巴。",
 "proneY": "俯卧Y字。额头垫毛巾，下巴微收，眼睛看地面。双臂摆成Y字，拇指朝天花板。先把肩胛骨往后下方收，再把手臂抬离地面三到五厘米，停三秒。不要耸肩，不要抬头，不要用腰。",
 "proneT": "俯卧T字。额头垫毛巾，眼睛看地面。双臂向两侧平伸成T字，拇指朝天花板。先把两侧肩胛骨往脊柱方向夹，再抬起手臂，停三秒，慢慢放下。脖子和肩膀上面保持放松。",
 "pullapart": "弹力带拉开。双手掌心朝上，与肩同宽握住弹力带，手臂平举到肩高。肩膀下沉，肋骨往下收。手臂基本伸直，向两侧拉开，拉到肩头快要往前顶之前就停。停两秒，用三秒慢慢放回。",
 "row": "弹力带站姿划船。弹力带固定在胸口高度，面对锚点站好。先把肩往后下收，再让手肘贴着身体往后拉，拉到躯干两侧就停。身体不后仰，肩头不往前顶。停两秒，三秒慢放。",
 "facepull": "弹力带面拉。弹力带固定在额头高度，掌心朝下握住。拉向眉心，手肘抬高，向两侧后方打开。到底时上臂和地面平行，拳头比手肘高，像展示肱二头肌。头不要往前迎，不要耸肩。",
 "extrot": "弹力带外旋。站直，双手掌心朝上握住弹力带，手肘贴住身体两侧，弯成九十度。手肘不离开身体，两个前臂像开门一样向外转，同时肩胛骨轻轻往后下收。停两秒，三秒慢慢收回。不要耸肩，不要挺腰。",
 "pushupplus": "俯卧撑加强版。从跪姿俯卧撑的顶端开始，双手在肩正下方，手肘伸直，头、背、膝成一条线。推地板，把两个肩胛骨之间顶高两三厘米，再慢慢落下。手肘全程不弯，不塌腰。太难就先在墙上做。",
 "wallslide": "靠墙滑动。面向墙站，前臂小指一侧贴墙，两肘与肩同宽同高，身体略前倾。一边把前臂往墙里推，一边向上滑成Y字，停两秒，再滑下来。发力感在腋下侧肋。不要耸肩，不要塌腰。",
 "proneExt": "俯卧胸椎伸展。俯卧，额头贴地，双臂放在身体两侧，拇指朝上，掌心朝向身体。下巴微收，眼睛看地面。肩胛骨往后下收，只把胸口抬离地面三到五厘米，下肋和肚子贴地。不要抬头，不要用腰。",
 "seatreset": "坐姿复位。坐在椅子前半部分，双脚踩地。下巴往后收，让耳朵回到肩膀正上方；胸口轻轻往上提；肩胛骨往后、往下收。保持五秒再放松，只用三成力。平时工作，每三四十分钟做一次。",
}
PHASES = {
 "就位": "请就位。",
 "保持": "开始，保持住。",
 "轻轻点头": "开始，轻轻点头。",
 "静躺放松": "静躺放松。",
 "换到左侧": "换到左侧。",
 "换到右侧": "换到右侧。",
 "泡沫轴上移 2–3 cm": "泡沫轴往上挪两三厘米。",
 "组间休息": "休息一下。",
 "今天的训练完成了": "今天的训练全部完成，辛苦了！",
}

items = []  # (id, 页面原文, 朗读文本)
for k, sp in PREP.items(): items.append((f"prep_{k}", f"prep:{k}", sp))
for i, (orig, sp) in enumerate(PHASES.items()): items.append((f"p{i:02d}", orig, sp))
for n in range(1, 21): items.append((f"c{n:02d}", str(n), cn(n) + "。"))

def main():
    out = HERE / "voice"; raw = Path(sys.argv[1]) if len(sys.argv) > 1 else out / "_raw"
    out.mkdir(exist_ok=True)
    raw.mkdir(parents=True, exist_ok=True)
    todo = [(i, sp) for i, _, sp in items if not (out / f"{i}.mp3").exists()]
    spec = {"speakers": {"n": {"ref": str(REF), "ref_text": REF_TEXT}},
            "lines": [{"id": i, "speaker": "n", "text": sp} for i, sp in todo
                      if not (raw / "raw" / f"{i}.wav").exists()]}
    if spec["lines"]:
        (raw / "spec.json").write_text(json.dumps(spec, ensure_ascii=False, indent=1))
        tts = RV / "projects/20261205-lipoma/tools/qwen_tts.py"
        subprocess.run([sys.executable, str(tts), str(raw / "spec.json"), str(raw), "raw"], check=True,
                       env={**__import__("os").environ, "HF_HUB_OFFLINE": "1"})
    # 后处理：去首尾静音、整体变速、统一响度（比视频略响，便于离电脑稍远时听清），转 mp3
    af = ("silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.06,areverse,"
          "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.06,areverse,"
          f"atempo={TEMPO},loudnorm=I=-14:TP=-1:LRA=11")
    for i, _ in todo:
        enc = ["-ar", "24000", "-b:a", "32k"] if i.startswith("prep_") else ["-ar", "44100", "-b:a", "64k"]
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(raw / "raw" / f"{i}.wav"), "-af", af,
                        *enc, "-ac", "1", str(out / f"{i}.mp3")], check=True)
    man = {orig: f"voice/{i}.mp3" for i, orig, _ in items}
    # 以 base64 内嵌进 index.html（页面单文件即可离线使用，不依赖旁边的音频文件）
    import base64, re
    data = {k: "data:audio/mpeg;base64," + base64.b64encode((HERE / v).read_bytes()).decode() for k, v in man.items()}
    page = HERE / "index.html"
    html = page.read_text(encoding="utf-8")
    # 每条语音的时长（秒）：页面据此决定准备时间
    dur = {}
    for k, v in man.items():
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(HERE / v)],
                           capture_output=True, text=True, check=True)
        dur[k] = round(float(r.stdout.strip()), 2)
    block = ("<script id=\"voice-data\">/* 自动生成：tools/build_voice.py。页面原文 → 预合成语音 */\nwindow.VOICE = "
             + json.dumps(data, ensure_ascii=False) + ";\nwindow.VOICE_DUR = " + json.dumps(dur, ensure_ascii=False) + ";\n</script>")
    html, n = re.subn(r'<script id="voice-data">.*?</script>', lambda m: block, html, flags=re.S)
    assert n == 1, "index.html 中缺少 voice-data 占位"
    page.write_text(html, encoding="utf-8")
    print(f"共 {len(man)} 条")

if __name__ == "__main__":
    main()
