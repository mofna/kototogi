"""出典への帰属と、解釈を否定する結びを点検する。"""
from __future__ import annotations

import re

# The action concerns non-participation, not an unsuccessful experiment.
AUTHOR = re.compile(r'(?:筆者|(?<![の原文])著者(?!ら)|執筆者|私(?:たち|達)?|当方|こちら)(?:自身|自ら)?')
ACTION = re.compile(r'再実行|再検証|追試|実行|検証|実測|測定|実験|確認|再現')
NONPARTICIPATION = re.compile(
    r'(?:結果|報告|検証)(?:ではない|ではありません|でない|ではなく)'
    r'|(?:実行|実施|検証|測定|確認|追試|実験)(?:は|を)?(?:していない|していません|しておらず|せず|しなかった|しませんでした)'
    r'|行って(?:いない|いません|おらず)|行わ(?:ない|なかった)|(?:未実施|未検証|未実行)')
NEGATIVE_CLOSURE = re.compile(
    r'(?:根拠|証拠|証明|保証|確認|代替|結論|判断材料)(?:に|と|を)?は?(?:ならない|なりません|できない|できません)'
    r'|(?:示す|意味する)(?:もの|情報|値)(?:ではない|ではありません)'
    r'|(?:証明|保証|確認|断定)(?:するもの|する情報|できるもの)?(?:ではない|にはならない)'
    r'|(?:成功|安全|無害|完了|解消|解決).{0,15}(?:を意味しない|を意味しません)')
NEGATIVE_END = re.compile(r'(?:ない|ません|未確認|未実施|未検証|未達成|未完了|未解決|不明)[。！？!?]*$')


def author_disclaimer(text: str) -> bool:
    """Identify an author's non-participation aside; leave experimental failures alone."""
    for who in AUTHOR.finditer(text):
        tail = text[who.end():]
        action = ACTION.search(tail)
        if action and NONPARTICIPATION.search(tail[action.start():]):
            return True
    return False


# Wording candidates for relevance review; none asserts that the fact is dispensable.
SCOPE_NOTICES = {
    'interpretation': NEGATIVE_CLOSURE,
    'qualification': re.compile(
        r'(?:という|といった)?(?:意味|わけ)(?:ではない|ではありません)$'
        r'|とは限(?:らない|りません)$|に(?:過ぎない|すぎない|過ぎません|すぎません)$'
        r'|(?:すべて|全て|あらゆる|全(?:環境|条件|形式|用途|体)).{0,30}(?:ではない|ではありません)$'),
    'followup': re.compile(
        r'(?:引き続き|今後(?:も|は)?|別途|後日).{0,24}(?:確認|検証|調査|評価|検討|対応|監視)'
        r'(?:する|します|していく|していきます|を続ける|を続けます|対象(?:である|です)|が必要(?:です|である)?)$'
        r'|(?:確認|検証|評価|調査|検討)を(?:続ける|続けます)$'),
    'remaining': re.compile(
        r'(?:(?:検証|確認|調査|比較|対応|接続|展開|移行|課題|作業|制約|採用|修正|拡張|範囲)'
        r'(?:の(?:必要|余地)|待ち|事項|対象|範囲)?(?:は|も|が)(?:なお|まだ|引き続き|一部)?'
        r'(?:残る|残ります|残っている|残っています)|(?:残作業|今後の課題)(?:である|です|だ|となる|となります)?)$'),
    'unsettled': re.compile(r'(?:未確定|未集計|未判定|未決定|不明)(?:である|です|だ|のまま(?:である|です)?)?$'),
    'other_scope': re.compile(r'別(?:用途|の(?:用途|範囲|作業|実績|対象))'
                              r'(?:になる|になります|となる|となります|である|です|だ)?$'),
    'unperformed': re.compile(
        r'(?:検証|確認|調査|比較|測定|実行|集計|試験).{0,18}'
        r'(?:未実施|未検証|未確認|未完了|未完|していない|していません|行っていない|行っていません)'
        r'(?:である|です|だ|のまま(?:である|です)?)?$'),
}


def scope_notice(text: str) -> dict | None:
    """Pick a scope/pending-work aside for a context decision, not automatic deletion."""
    text = re.sub(r"\s+", "", text).rstrip('。！？!?」』）)]”"')
    for family, pattern in SCOPE_NOTICES.items():
        match = pattern.search(text)
        if match:
            return {'family': family, 'phrase': match[0]}
    return None


def review_status(findings: list[dict], *, retain_context=(), author_method_request=None) -> dict:
    """Require a decision for each context-review span, including overlapping rules."""
    observations = [o for f in findings if f['category'] == 'structure'
                    for o in f['data'].get('observations', [])]
    required = [o['span'] for o in observations if o['rule'] == 'S08']
    candidates = list({(o['span']['start'], o['span']['end']): o['span']
                       for o in observations if o['rule'] in ('S11', 'S12')}.values())
    # CLI and stored decisions meet at this boundary.
    notes = {}
    for pair in retain_context:
        if len(pair) != 2 or not all(isinstance(x, str) and x.strip() for x in pair):
            raise ValueError('--retain-contextには該当文と、残す目的を指定してください。')
        text, reason = (x.strip() for x in pair)
        matches = [s for s in candidates if s['text'].strip() == text]
        if not matches and (position := re.fullmatch(r'@(\d+):(.*)', text, re.S)):
            matches = [s for s in candidates if s['start'] == int(position[1])
                       and s['text'].strip() == position[2].strip()]
        if len(matches) > 1:
            starts = ', '.join(str(s['start']) for s in matches)
            raise ValueError(f'同じ候補が複数あります。@開始位置:該当文で指定してください（開始位置: {starts}）。')
        if len(matches) != 1 or matches[0]['start'] in notes:
            raise ValueError('--retain-contextの該当文を現在の採否候補と一意にそろえてください。')
        notes[matches[0]['start']] = reason
    pending = [s for s in candidates if s['start'] not in notes]
    retained = [{'span': s, 'reason': notes[s['start']]} for s in candidates
                if s['start'] in notes]
    return {'required_rewrites': required, 'required_context_reviews': pending,
            'retained_context': retained, 'author_method_request': author_method_request,
            'ready': (not required or author_method_request is not None) and not pending}



def closure_profile(text: str, source: str = '<input>') -> dict:
    # Deferred import avoids an editorial/structure import cycle.
    from structure import parse_markdown, compact
    doc = parse_markdown(text, source)
    sentences = [s for b in doc.paragraphs for s in b.sentences]
    def spans(rx):
        return [doc.location(s.start, s.end) for s in sentences if rx.search(compact(s.scan))]
    return {
        'method': 'prose-2 / editorial-4',
        'sentences': len(sentences),
        'negative_endings': len([s for s in sentences if NEGATIVE_END.search(compact(s.scan))]),
        'niwa_naranai': len([m for s in sentences for m in re.finditer('にはならない', s.scan)]),
        'negative_closures': spans(NEGATIVE_CLOSURE),
        'scope_notices': [dict(doc.location(s.start, s.end), **candidate)
                          for s in sentences if (candidate := scope_notice(s.scan))],
        'author_disclaimers': [doc.location(s.start, s.end) for s in sentences if author_disclaimer(s.scan)],
    }
