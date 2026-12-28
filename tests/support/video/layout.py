"""検査済みの画面を切り取らず、操作対象・役割・進捗と字幕を独立した領域に配置する。"""

import base64
import os
import subprocess
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from playwright.sync_api import sync_playwright

from packages.frontend.src.web_app.content.guide_workflows import ROLES, WORKFLOWS
from tests.support.video.plan import Shot

FPS = 30
WIDTH, HEIGHT = 1920, 1080
ACTIONS = {"input": "入力", "select": "選択", "click": "クリック", "result": "確認"}
TITLE = {**ROLES, "preauth": "ログイン前"}


@dataclass(frozen=True)
class Plate:
    key: str
    frames: int
    cursor: str
    x: int
    y: int


def check_glyphs(shots: tuple[Shot, ...]) -> None:
    """日本語書体の実際の収録文字と、合成する全ての文字を照合する。"""
    labels = ["継手API 0123456789 / タップ", *ACTIONS.values(), *TITLE.values()]
    labels.extend(WORKFLOWS[s.chapter - 1].title + s.text for s in shots)
    for weight in ("Regular", "Bold"):
        font = subprocess.check_output(
            ["fc-match", "-f", "%{family}", "Noto Sans CJK JP:style=" + weight], text=True
        )
        chars = subprocess.check_output(
            ["fc-match", "-f", "%{charset}", "Noto Sans CJK JP:style=" + weight], text=True
        )
        missing = set(map(ord, "".join(labels)))
        for item in chars.split():
            start, *end = item.split("-")
            missing.difference_update(range(int(start, 16), int(end[0] if end else start, 16) + 1))
        if "Noto Sans CJK JP" not in font or missing:
            raise ValueError("字幕に必要な日本語フォントがありません")


# 画面の四辺に余白を取り、枠線も字幕帯に重ならないようにする。
DRAW = r"""async ({png, box, pixels, role, number, name, text, current, total, action}) => {
    const im = new Image();
    im.src = "data:image/png;base64," + png;
    await im.decode();
    if (im.width !== pixels[0] || im.height !== pixels[1]) throw Error("画像寸法が異なります");
    const canvas = document.createElement("canvas");
    canvas.width=1920; canvas.height=1080;
    const c = canvas.getContext("2d");
    function rect(x,y,w,h,color,r=0) {
        c.fillStyle=color; c.beginPath(); c.roundRect(x,y,w,h,r); c.fill();
    }
    function font(size,weight=700) {
        c.font=weight + " " + size + 'px "Noto Sans CJK JP"';
        c.textBaseline="middle";
    }
    function label(t,x,y,width,col,align="left") {
        if (c.measureText(t).width>width) throw Error("文字が表示領域を超えました");
        c.textAlign=align; c.fillStyle=col; c.fillText(t,x,y);
    }
    const ink="#0c1932", surface="#182a46", mint="#68e6d1", white="#f9fbff";
    rect(0,0,1920,1080,surface);
    rect(0,0,1920,76,ink);
    rect(39,13,76,48,mint,12);
    font(30); label(number,77,36,70,ink,"center");
    font(33); label(name,140,36,1120,white);
    font(26); label(role,1463,36,240,mint,"right");
    rect(1490,24,2,26,"#506682");
    label(current+" / "+total,1580,36,148,white,"center");
    label("継手API",1880,36,200,"#c0cfe9","right");
    rect(0,72,1920*current/total,5,mint);
    const scale=Math.min(1876/im.width,840/im.height);
    const left=Math.round((1920-im.width*scale)/2), top=Math.round(508-im.height*scale/2);
    c.imageSmoothingQuality="high";
    c.drawImage(im,left,top,im.width*scale,im.height*scale);
    const x=Math.round(left+box[0]*scale), y=Math.round(top+box[1]*scale);
    const w=Math.round(box[2]*scale),h=Math.round(box[3]*scale);
    if (w<=0 || h<=0 || x<12 || y<88 || x+w>1908 || y+h>929) throw Error("強調位置が不正です");
    c.beginPath(); c.roundRect(x-5,y-5,w+10,h+10,Math.min(10,h/2));
    c.strokeStyle=ink; c.lineWidth=9; c.stroke();
    c.strokeStyle="#ffcc51"; c.lineWidth=5; c.stroke();
    rect(0,940,1920,140,ink);
    rect(42,978,190,64,action==="確認" ? mint : "#ffcc51",14);
    font(31); label(action,137,1009,184,ink,"center");
    font(39,700);
    const limit = 1580;
    let lines=[text];
    if (c.measureText(text).width>limit) {
        let best=Infinity;
        for(let i=1;i<text.length;i++) {
            const a=text.slice(0,i), b=text.slice(i);
            if (/^[、。，．・：！？）」』］]/.test(b) || /[（「『［]$/.test(a) ||
                /[a-zA-Z0-9]$/.test(a)&&/^[a-zA-Z0-9]/.test(b)) continue;
            const aw=c.measureText(a).width,bw=c.measureText(b).width;
            if(Math.max(aw,bw)>limit) continue;
            const score=Math.abs(aw-bw) - (a.endsWith("。")?1000:a.endsWith("、")?550:0);
            if(score<best) {best=score; lines=[a,b];}
        }
    }
    lines.forEach((line,i)=>label(line,276,(lines.length===1?1007:980)+55*i,limit,white));
    return [canvas.toDataURL().split(",")[1], x+Math.min(160,Math.round(w*.6)),y+Math.round(h*.58)];
}"""

POINTER = """touch => {
    const canvas=document.createElement("canvas");
    canvas.width=144; canvas.height=144;
    const c=canvas.getContext("2d"), frames=[];
    for(let f=0;f<50;f++) {
        c.clearRect(0,0,144,144);
        c.save();
        c.translate(72,72);
        if (f>=19 && f<=40) {
            const p=(f-19)/22;
            c.globalAlpha=1-p;
            c.beginPath(); c.arc(0,0,10+52*p,0,Math.PI*2);
            c.strokeStyle="#0c1932"; c.lineWidth=9; c.stroke();
            c.strokeStyle="#ffcc51"; c.lineWidth=5; c.stroke();
            c.globalAlpha=1;
        }
        if (!touch) {
            c.globalAlpha=Math.min(1,(f+1)/6,(50-f)/9);
            if(f>=19 && f<=22) c.scale(.79,.79);
            const arrow=new Path2D("M 0 0 L 3 43 L 14 32 L 24 52 L 33 48 L 23 28 L 38 27 Z");
            c.lineJoin="round"; c.lineWidth=5; c.strokeStyle="#0c1932"; c.stroke(arrow);
            c.fillStyle="#ffffff"; c.fill(arrow);
        }
        c.restore();
        frames.push(canvas.toDataURL().split(",")[1]);
    }
    return frames;
}"""


def plates(root: Path, shots: tuple[Shot, ...], rows: dict[str, dict]) -> Iterator[Plate]:
    """通信を止めた編集用ブラウザーに、検証済みの画像・強調位置とガイドの文字列だけを渡す。"""
    check_glyphs(shots)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        page = browser.new_page(offline=True)
        for cursor in ("touch", "mouse"):
            for i, frame in enumerate(page.evaluate(POINTER, cursor == "touch")):
                (root / f"{cursor}{i:02}.png").write_bytes(base64.b64decode(frame))
        for shot in shots:
            row = rows[shot.key]
            mobile = row["viewport"][0] < 700
            cursor = "" if row["kind"] == "result" else "touch" if mobile else "mouse"
            action = "タップ" if mobile and row["kind"] == "click" else ACTIONS[row["kind"]]
            workflow = WORKFLOWS[shot.chapter - 1]
            current = list(dict(workflow.points)).index(shot.key) + 1
            picture, x, y = page.evaluate(
                DRAW,
                {
                    "png": base64.b64encode((root / f"{shot.key}.png").read_bytes()).decode(),
                    "pixels": row["pixels"],
                    "box": row["target_px"],
                    "role": TITLE[shot.role],
                    "number": f"{shot.chapter:02}",
                    "name": workflow.title,
                    "action": action,
                    "text": shot.text,
                    "current": current,
                    "total": len(workflow.points),
                },
            )
            (root / f"plate-{shot.key}.png").write_bytes(base64.b64decode(picture))
            # 1秒の注視と、1秒につき最大7文字。100ミリ秒単位でフレーム境界と揃える。
            frames = max(40, 10 + (len(shot.text) * 10 + 6) // 7) * (FPS // 10)
            yield Plate(shot.key, frames, cursor, x, y)
        browser.close()
