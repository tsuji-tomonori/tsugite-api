/// 承認結果の応答消失
/// 保存とブラウザーへの応答を分け、古いカードからの再送と一覧の再取得を扱う。
module boarddelivery {
  var history: int
  var cardDone: bool
  action init = all { history' = 0, cardDone' = false }
  action approve(delivered) = all { history' = if (history == 0) history + 1 else history,
    cardDone' = (cardDone or delivered) }
  action reload = all { history' = history, cardDone' = history == 1 }
  action step = any { approve(false), approve(true), reload }
  /// 応答を失って再送しても判断は一回であり、完了カードには確定した履歴がある。
  val safe = history <= 1 and (cardDone implies history == 1)
  run lostTest = init.then(approve(false)).expect(not(cardDone) and history == 1)
    .then(approve(false)).then(reload).expect(cardDone and history == 1)
}
