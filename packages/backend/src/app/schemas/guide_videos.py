"""閲覧できる操作動画の索引と分割した映像の応答を定義する。"""

from pydantic import BaseModel


#: 操作動画で直接開ける手順
class GuideCue(BaseModel):
    #: ガイドの手順識別子
    step: str
    #: 業務の章番号
    chapter: str
    #: 操作画面のルート
    route: str
    #: 手順の開始位置（ミリ秒）
    start_ms: int
    #: 日本語字幕
    caption: str


#: 現在の役割で閲覧できる操作動画
class GuideMovie(BaseModel):
    #: 短編の番号または通し版の識別子
    edition: str
    #: 再生時間（ミリ秒）
    duration_ms: int
    #: 分割した映像の総数
    parts: int
    #: 映像全体のSHA-256
    sha256: str
    #: 再生順の手順と開始位置
    cues: list[GuideCue]


#: 配備済みの版と一致する操作動画の索引
class GuideLibrary(BaseModel):
    #: 配備したコミット
    revision: str
    #: 動画を生成した実行の識別子
    generation: str
    #: 利用者本人が視聴できる映像
    movies: list[GuideMovie]


#: 認証した利用者に渡す操作動画の一部
class GuideVideoPart(BaseModel):
    #: 先頭を0とする分割番号
    part: int
    #: 映像の指定範囲をBase64に変換した文字列
    content: str
