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

# 动作名：页面原文 → 朗读文本
NAMES = {
 "subocc": ("枕下肌群放松（双网球）", "枕下肌群放松。双网球。"),
 "pecmaj": ("门框拉伸 · 胸大肌", "门框拉伸，胸大肌。"),
 "pecmin": ("门框拉伸 · 胸小肌", "门框拉伸，胸小肌。"),
 "uptrap": ("上斜方肌拉伸", "上斜方肌拉伸。"),
 "levator": ("肩胛提肌拉伸", "肩胛提肌拉伸。"),
 "foam": ("泡沫轴胸椎伸展", "泡沫轴胸椎伸展。"),
 "openbook": ("侧卧开书式", "侧卧开书式。"),
 "chintuck": ("仰卧收下巴（颈深屈肌激活）", "仰卧收下巴。激活颈深屈肌。"),
 "chinlift": ("收下巴抬头（进阶）", "收下巴抬头，进阶版。"),
 "wallangel": ("靠墙天使", "靠墙天使。"),
 "proneY": ("俯卧 Y 字", "俯卧Y字。"),
 "proneT": ("俯卧 T 字", "俯卧T字。"),
 "pullapart": ("弹力带拉开", "弹力带拉开。"),
 "row": ("弹力带站姿划船", "弹力带站姿划船。"),
 "facepull": ("弹力带面拉（Face Pull）", "弹力带面拉。"),
 "pushupplus": ("俯卧撑加强版（Push-up Plus）", "俯卧撑加强版。"),
 "wallslide": ("靠墙滑动（前锯肌）", "靠墙滑动，练前锯肌。"),
 "proneExt": ("俯卧胸椎伸展", "俯卧胸椎伸展。"),
 "birddog": ("鸟狗式", "鸟狗式。"),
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
 "完成。10 秒后进入下一个动作": "这个动作完成了。十秒后，进入下一个。",
 "今天的训练完成了": "今天的训练全部完成，辛苦了！",
}

items = []  # (id, 页面原文, 朗读文本)
for k, (orig, sp) in NAMES.items(): items.append((f"n_{k}", orig, sp + "请就位。"))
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
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(raw / "raw" / f"{i}.wav"), "-af", af,
                        "-ar", "44100", "-ac", "1", "-b:a", "64k", str(out / f"{i}.mp3")], check=True)
    man = {orig: f"voice/{i}.mp3" for i, orig, _ in items}
    # 以 base64 内嵌进 index.html（页面单文件即可离线使用，不依赖旁边的音频文件）
    import base64, re
    data = {k: "data:audio/mpeg;base64," + base64.b64encode((HERE / v).read_bytes()).decode() for k, v in man.items()}
    page = HERE / "index.html"
    html = page.read_text(encoding="utf-8")
    block = "<script id=\"voice-data\">/* 自动生成：tools/build_voice.py。页面原文 → 预合成语音 */\nwindow.VOICE = " + json.dumps(data, ensure_ascii=False) + ";\n</script>"
    html, n = re.subn(r'<script id="voice-data">.*?</script>', lambda m: block, html, flags=re.S)
    assert n == 1, "index.html 中缺少 voice-data 占位"
    page.write_text(html, encoding="utf-8")
    print(f"共 {len(man)} 条")

if __name__ == "__main__":
    main()
