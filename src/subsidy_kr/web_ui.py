"""사람용 단일 페이지 웹 UI (`GET /`) — 로그인 없이 30초 조건 선택.

원칙
----
1. **외부 의존 0**: CSS·JS·아이콘 전부 인라인(CDN·폰트·트래커 없음). CSP가 외부 로드를 막는다.
2. **개인정보 최소**: 판정 폼에서는 주민등록번호·이름·연락처를 받지 않는다. 입력값은 요청 1회로만
   쓰고 서버에 저장하지 않는다(카운터에도 남기지 않음). 예외는 맨 아래 **문의 카드** 하나로,
   거기 직접 적은 연락처만 `POST /v1/inquiry` 로 보내 회신 목적으로 보관하고 화면은 접수번호만 받는다.
3. **단정 금지**: 판정 문구는 "가능성/확인 필요/정보 부족/해당 없음" 네 가지로만 쓴다.
4. **근거 우선**: 카드마다 사유·선정기준 원문·문의처·기준일·출처를 접어서 함께 보여 준다.
5. **두 트랙**: '개인·가구'와 '창업·소상공인·기업'을 한 화면에서 전환한다.
"""
from __future__ import annotations

import json
from typing import Any, Dict, List, Optional, Tuple

from . import conditions, guides, programs, regions, site_verification
from .version import __version__

SERVICE_NAME = "GRNT"
SERVICE_TITLE_KO = "개인·창업 통합 지원금 판정기"
SERVICE_TAGLINE = "Grants, simplified."
SERVICE_SUBTITLE_EN = "KOREA GRANT & SUBSIDY INTELLIGENCE"

# 홈의 짧은 질문-답변 — 화면 FAQ 카드와 JSON-LD `FAQPage` 가 **같은 문장**을 쓴다.
# AI 검색은 홈에서 바로 답을 인용하므로, 답은 한 문단으로 끝나게 쓰고 확정 판정처럼 읽히는
# 표현은 쓰지 않는다.
HOME_FAQ: List[Tuple[str, str]] = [
    (
        "GRNT는 무료인가요?",
        "네. 회원가입·결제 없이 무료로 씁니다. 개인·가구 지원금 판정, 창업·소상공인·기업 "
        "지원사업 판정, 거래처 일괄 매칭까지 같은 조건으로 제공합니다.",
    ),
    (
        "지원금을 받을 수 있는지 확정해 주나요?",
        "확정하지 않습니다. 정부24 보조금24가 제도마다 공개한 자격 코드와 K-Startup·기업마당 "
        "공고의 신청자격을 대조해 받을 가능성 높음 / 조건 확인 필요 / 정보 부족 / 해당 없음 "
        "네 가지로만 알려 드리며, 최종 수급·선정은 소관기관 심사로 결정됩니다.",
    ),
    (
        "무엇을 입력해야 하나요?",
        "이름·주민등록번호 없이 나이, 성별, 거주 시·도와 시·군·구, 소득구간, 상황(임신·출산·"
        "무주택·구직·장애 등)을 고르면 됩니다. 창업·기업은 예비창업/운영 중, 업력, "
        "소상공인·중소기업, 업종을 고릅니다. 입력값은 판정에만 쓰고 서버에 저장하지 않습니다.",
    ),
    (
        "지자체 지원금도 나오나요?",
        "네. 시·도와 시·군·구 공고를 같은 카탈로그에 담고, 시·도별 허브(/regions/)에서 "
        "지역별 공고 수와 마감 입박 목록을 볼 수 있습니다. 지자체 원본의 선정기준이 비어 있으면 "
        "조건 확인 필요로 표시합니다.",
    ),
]


def _home_faq_html() -> str:
    items = "".join(
        f'<details class="block"><summary>Q. {question}</summary>'
        f'<div class="block-body"><p class="sub">A. {answer}</p></div></details>'
        for question, answer in HOME_FAQ
    )
    return f"""<section class="card" id="faq">
      <h2>자주 묻는 질문</h2>
      <p class="sub">처음 쓰는 분이 먼저 묻는 네 가지만 짧게 정리했습니다. 근거 조문·기준은
      <a href="/guides/">질문형 가이드</a>에 있습니다.</p>
      {items}
    </section>"""

BASE_CSS = """
:root{
  --bg:#f5f7fb; --card:#ffffff; --ink:#12161f; --ink-soft:#525c6d; --line:#dde3ec;
  --surface-2:#f8f9fb; --surface-3:#eef1f6; --on-brand:#ffffff;
  --brand:#1c5bd8; --brand-soft:#e8effc; --brand-ink:#12327a;
  --ok:#0d7a4a; --ok-soft:#e2f5ea; --warn:#8a5300; --warn-soft:#fdf0d8;
  --info:#1e5d91; --info-soft:#e6f0f9; --danger:#9c2b26; --danger-soft:#fbe9e7;
  --radius:16px;
}
@media (prefers-color-scheme: dark){
  :root{--bg:#0d1117; --card:#161b22; --ink:#e9eef6; --ink-soft:#a9b3c3; --line:#293240;
    --surface-2:#1b2230; --surface-3:#222b39; --on-brand:#0b1220;
    --brand:#7fa6ff; --brand-soft:#18243d; --brand-ink:#cfe0ff;
    --ok:#5fd39a; --ok-soft:#12291f; --warn:#f0bb63; --warn-soft:#2a2113;
    --info:#8ab8e8; --info-soft:#132436; --danger:#f0998f; --danger-soft:#2c1615;}
}
*{box-sizing:border-box}
[hidden]{display:none !important}
html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--bg);color:var(--ink);font-size:16.5px;line-height:1.65;
  font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","Apple SD Gothic Neo","Malgun Gothic","Noto Sans KR",sans-serif}
a{color:var(--brand);text-underline-offset:3px}
.wrap{max-width:720px;margin:0 auto;padding:0 18px 64px}
/* 머리글 — 마크·이름 한 줄만. 배지·버전·설명은 푸터로 내렸다. */
header.top{display:flex;align-items:center;gap:10px;padding:18px 0 6px}
.mark{width:30px;height:30px;border-radius:9px;background:var(--brand);color:var(--on-brand);
  display:flex;align-items:center;justify-content:center;font-weight:800;font-size:15px;flex:0 0 auto}
.brand-name{font-size:16px;font-weight:800;letter-spacing:.01em}
.hero{padding:16px 0 24px}
.hero h1{margin:0;font-size:27px;line-height:1.32;letter-spacing:-.7px;font-weight:800;
  overflow-wrap:break-word}
.hero p{margin:10px 0 0;font-size:15.5px;color:var(--ink-soft);line-height:1.6}
@media (max-width:520px){.hero h1{font-size:25px}}
.card{background:var(--card);border:1px solid var(--line);border-radius:var(--radius);
  padding:22px 20px;box-shadow:0 1px 2px rgba(16,24,40,.04)}
.card+.card{margin-top:16px}
.card h2{font-size:17.5px;margin:0 0 8px;letter-spacing:-.2px}
.sub{margin:0 0 14px;color:var(--ink-soft);font-size:14px;line-height:1.65}
.sub:last-child{margin-bottom:0}
/* 대상 선택 — 두 개만 */
.track{display:flex;gap:8px;margin:0 0 18px}
.track label{position:relative;flex:1 1 0;min-width:0}
.track input{position:absolute;opacity:0;width:1px;height:1px}
.track span{display:block;text-align:center;cursor:pointer;padding:14px 8px;border-radius:12px;
  border:1px solid var(--line);background:var(--surface-2);color:var(--ink-soft);
  font-weight:800;font-size:15.5px}
.track input:checked+span{background:var(--brand);border-color:var(--brand);color:var(--on-brand)}
.track input:focus-visible+span{outline:2px solid var(--brand);outline-offset:2px}
.row2{display:grid;grid-template-columns:1fr 1fr;gap:0 12px}
@media (max-width:520px){.row2{grid-template-columns:1fr}}
.field{display:block;margin:0 0 14px}
.lab{display:block;font-size:13.5px;font-weight:700;margin-bottom:6px}
.lab .opt{font-weight:500;color:var(--ink-soft);font-size:12.5px;margin-left:4px}
input[type=text],input[type=number],select{width:100%;font:inherit;font-size:16px;color:var(--ink);
  background:var(--bg);border:1px solid var(--line);border-radius:12px;padding:13px 14px}
/* 선택 상자는 플랫폼 기본 화살표를 그대로 둔다 — 모바일에서 '누를 수 있다'는 표시가 된다. */
select{cursor:pointer;padding-right:10px}
input[type=text].big{font-size:17px;padding:15px 15px}
input:focus,select:focus{outline:2px solid var(--brand);outline-offset:1px;border-color:transparent}
button.primary{font:inherit;font-size:16.5px;font-weight:800;color:var(--on-brand);background:var(--brand);
  border:0;border-radius:14px;padding:16px 22px;cursor:pointer;min-height:56px}
button.primary.big{width:100%;display:block;font-size:17.5px;margin-top:4px}
button.primary:disabled{opacity:.6;cursor:progress}
button.ghost{font:inherit;font-size:14.5px;font-weight:700;color:var(--ink);background:var(--card);
  border:1px solid var(--line);border-radius:11px;padding:12px 18px;cursor:pointer;min-height:44px}
button.ghost:hover{border-color:var(--brand);color:var(--brand-ink)}
.examples{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin-top:16px;
  padding-top:14px;border-top:1px dashed var(--line)}
.examples>span{font-size:12.5px;color:var(--ink-soft)}
.examples button{font:inherit;font-size:13.5px;font-weight:700;padding:8px 13px;border-radius:999px;
  background:var(--brand-soft);border:1px solid transparent;color:var(--brand-ink);cursor:pointer}
.examples button:hover{border-color:var(--brand)}
/* 세부 조건 — 기본은 접힘 */
details{border-radius:12px}
details.more-conditions{margin-top:16px;background:var(--surface-2);border:1px solid var(--line);
  padding:13px 14px}
details.more-conditions summary{cursor:pointer;font-weight:800;font-size:14.5px;color:var(--ink)}
details.more-conditions summary span{font-weight:500;color:var(--ink-soft);font-size:12.5px;margin-left:6px}
details.more-conditions .grid{margin-top:16px}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:0 14px}
.grid .full{grid-column:1/-1}
@media (max-width:520px){.grid{grid-template-columns:1fr}}
.seg{display:flex;gap:6px;flex-wrap:wrap}
.seg label{position:relative;flex:1 1 0;min-width:88px}
.seg input{position:absolute;opacity:0;width:1px;height:1px}
.seg span{display:block;text-align:center;cursor:pointer;font-size:14px;font-weight:700;
  padding:10px 6px;border:1px solid var(--line);border-radius:10px;background:var(--card);color:var(--ink-soft)}
.seg input:checked+span{background:var(--brand-soft);border-color:var(--brand);color:var(--brand-ink)}
.seg input:focus-visible+span{outline:2px solid var(--brand);outline-offset:2px}
.chips{display:flex;flex-wrap:wrap;gap:8px}
.chips label{position:relative}
.chips input{position:absolute;opacity:0;width:1px;height:1px}
.chips span{display:inline-block;cursor:pointer;font-size:13.5px;font-weight:600;padding:9px 13px;
  border:1px solid var(--line);border-radius:999px;background:var(--card);color:var(--ink-soft)}
.chips input:checked+span{background:var(--brand-soft);border-color:var(--brand);color:var(--brand-ink)}
.chips input:focus-visible+span{outline:2px solid var(--brand);outline-offset:2px}
.check-line{display:flex;align-items:center;gap:8px;font-size:14px;color:var(--ink-soft);
  margin-top:6px;cursor:pointer}
.hint{display:block;margin-top:6px;font-size:12.5px;color:var(--ink-soft);line-height:1.55}
.actions{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin-top:16px}
.status{margin-top:12px;font-size:14px;color:var(--ink-soft)}
.status:empty{display:none}
.alt-track{margin:16px 0 0;font-size:13.5px;color:var(--ink-soft)}
.alt-track label{display:inline-flex;align-items:center;cursor:pointer}
.alt-track input{margin:0 7px 0 0}
.alt-track span{text-decoration:underline}
/* 결과 — 위에 요약 한 칸, 아래에 카드 */
.summary{padding:20px;border-radius:14px;background:var(--surface-2);border:1px solid var(--line)}
.sum-main{margin:0;font-size:16px;color:var(--ink-soft);font-weight:700}
.sum-main b{font-size:30px;color:var(--ink);font-weight:800;letter-spacing:-.8px;margin:0 3px}
.sum-sub{margin:6px 0 0;font-size:14px;color:var(--ink-soft)}
.sum-sub b{color:var(--ok);font-weight:800}
.counts{display:flex;gap:8px;flex-wrap:wrap;margin:16px 0 2px}
.counts button{font:inherit;font-size:13.5px;font-weight:700;padding:8px 13px;border-radius:999px;
  background:var(--surface-2);border:1px solid var(--line);color:var(--ink-soft);cursor:pointer}
.counts button.active{background:var(--ink);border-color:var(--ink);color:var(--card)}
.counts button:focus-visible{outline:2px solid var(--brand);outline-offset:2px}
.share-bar{display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin:14px 0 6px}
.share-bar button{font:inherit;font-size:13px;font-weight:700;padding:8px 12px;border-radius:10px;
  border:1px solid var(--line);background:var(--surface-2);color:var(--ink);cursor:pointer;min-height:40px}
.share-bar button:hover{border-color:var(--brand);color:var(--brand-ink)}
.share-flash{font-size:12.5px;font-weight:700;color:var(--ok)}
.share-flash.is-error{color:var(--danger)}
.result{border:1px solid var(--line);border-radius:14px;padding:18px 18px 12px;background:var(--card)}
.result+.result{margin-top:10px}
.result-top{display:flex;gap:10px;justify-content:space-between;align-items:flex-start}
.result h3{margin:0;font-size:17px;line-height:1.42;letter-spacing:-.2px;font-weight:800;flex:1;
  min-width:0;overflow-wrap:break-word}
.badge{font-size:12px;font-weight:800;padding:5px 10px;border-radius:999px;white-space:nowrap;margin-top:2px}
.badge.eligible_likely{background:var(--ok-soft);color:var(--ok)}
.badge.check_needed{background:var(--warn-soft);color:var(--warn)}
.badge.insufficient_info{background:var(--info-soft);color:var(--info)}
.badge.ineligible{background:var(--danger-soft);color:var(--danger)}
.amount{margin:12px 0 0;font-size:15px;line-height:1.6;color:var(--ink);
  display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.meta{margin:8px 0 0;font-size:13.5px;color:var(--ink-soft)}
.meta b{color:var(--warn);font-weight:800}
.cta{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-top:14px}
.cta a{font-size:14px;font-weight:800;padding:10px 16px;border-radius:10px;text-decoration:none;
  background:var(--brand);color:var(--on-brand)}
.cta a.ghost{background:var(--card);color:var(--brand-ink);border:1px solid var(--line)}
details.more{margin-top:12px;font-size:14px;color:var(--ink-soft)}
details.more summary{cursor:pointer;font-weight:700;color:var(--brand-ink);font-size:13.5px}
details.more p{margin:8px 0 0}
details.more ul{margin:6px 0 0;padding-left:18px}
details.more li{margin:4px 0}
.why{margin-top:10px}
.ask{margin-top:10px;padding:10px 12px;border-radius:10px;background:var(--info-soft);
  color:var(--info);font-size:13.5px}
.origin{font-size:12.5px;color:var(--ink-soft);margin-top:8px}
.empty{padding:28px 8px;text-align:center;color:var(--ink-soft);font-size:14.5px;line-height:1.7}
.more-row{margin-top:14px}
.more-row button{width:100%}
/* 접어 둔 보조 블록(일괄 매칭·가이드) */
details.block{margin:0}
details.block>summary{cursor:pointer;font-weight:800;font-size:16px;color:var(--ink);
  list-style-position:outside}
details.block>summary h2{display:inline;font-size:16px}
.block-body{padding-top:14px}
.links{display:flex;gap:10px 16px;flex-wrap:wrap;font-size:14px;margin-top:6px}
.notice{margin:0 0 4px;padding:12px 14px;border-radius:12px;background:var(--warn-soft);
  color:var(--warn);font-size:13.5px;line-height:1.6}
.foot{margin-top:22px;font-size:12.5px;color:var(--ink-soft);line-height:1.8}
.foot a{color:var(--ink-soft)}
.data-note{margin:20px 0 0;font-size:12.5px;color:var(--ink-soft)}
.privacy-more{margin-top:10px;font-size:12.5px;color:var(--ink-soft)}
.privacy-more summary{cursor:pointer;font-weight:700;color:var(--ink-soft)}
.privacy-more p{margin:8px 0 0;line-height:1.75}
/* 거래처 리포트 표 */
.table-wrap{overflow-x:auto;-webkit-overflow-scrolling:touch}
.report-table{width:100%;border-collapse:collapse;font-size:12.5px;margin-top:8px}
.report-table th,.report-table td{border:1px solid var(--line);padding:6px 8px;text-align:left;vertical-align:top}
.report-table th{background:var(--bg);font-weight:700;white-space:nowrap;font-size:11.5px}
.report-table td.nowrap{white-space:nowrap}
.report-table td.soon{color:var(--warn);font-weight:800;background:var(--warn-soft)}
.report-table a{font-weight:700}
.report-sec{margin-top:18px}
.report-sec h3{display:flex;gap:8px;align-items:baseline;flex-wrap:wrap;margin:0 0 4px;font-size:15px}
.report-sec h3 small{font-weight:500;color:var(--ink-soft);font-size:11.5px}
.report-actions{display:flex;gap:8px;flex-wrap:wrap;margin:0 0 12px}
.report-actions a,.report-actions button{font:inherit;font-size:13px;font-weight:700;padding:9px 14px;
  border-radius:10px;border:1px solid var(--line);background:var(--brand-soft);color:var(--brand-ink);
  text-decoration:none;cursor:pointer;min-height:40px;display:inline-flex;align-items:center}
.report-sum{display:flex;gap:8px;flex-wrap:wrap;margin:6px 0 4px}
.report-sum span{font-size:12.5px;font-weight:700;padding:5px 11px;border-radius:999px;
  background:var(--bg);border:1px solid var(--line);color:var(--ink-soft)}
.report-size{margin:12px 0 0;padding:11px 13px;border-radius:11px;background:var(--info-soft);color:var(--info);font-size:13px}
.report-size ul{margin:6px 0 0;padding-left:18px}
.report-size li{margin:2px 0}
textarea{width:100%;font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:12.5px;
  line-height:1.6;color:var(--ink);background:var(--bg);border:1px solid var(--line);border-radius:10px;
  padding:11px 12px;resize:vertical;min-height:150px}
textarea:focus{outline:2px solid var(--brand);outline-offset:1px;border-color:transparent}
.anon{margin:10px 0 0;padding:10px 13px;border-radius:10px;background:var(--ok-soft);color:var(--ok);
  font-size:12.5px;line-height:1.65}
.batch-client{margin-top:8px;padding:9px 12px;border:1px solid var(--line);border-radius:10px;
  background:var(--bg);font-size:13px}
.batch-client summary{cursor:pointer;font-weight:700;color:var(--ink)}
.batch-client p{margin:5px 0 0;font-size:12.5px;color:var(--ink-soft)}
.tag{display:inline-block;font-size:11px;font-weight:700;padding:3px 8px;border-radius:999px;
  background:var(--bg);border:1px solid var(--line);color:var(--ink-soft);margin-left:6px}
.guide-list{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:2px 20px;
  padding-left:18px;margin:8px 0 0;line-height:1.8;font-size:13.5px}
@media (max-width:680px){.guide-list{grid-template-columns:1fr}}
/* 사전 신청·문의 미니 카드 — 푸터 바로 위. 배경·글자 모두 토큰만 칠한다(다크 모드 대비). */
.inquiry{margin-top:22px;padding:18px 20px}
.inquiry h2{font-size:16px}
.inquiry .sub{margin-bottom:12px}
.inquiry .row{display:grid;grid-template-columns:1.15fr 1fr;gap:12px}
@media (max-width:680px){.inquiry .row{grid-template-columns:1fr}}
.inquiry textarea{min-height:72px;height:72px;font-family:inherit;font-size:14px;line-height:1.6;
  resize:vertical}
.inquiry-note{margin:10px 0 0;font-size:11.5px;color:var(--ink-soft);line-height:1.7}
pre.code{margin:10px 0 0;padding:12px 14px;border-radius:10px;background:var(--bg);
  border:1px solid var(--line);overflow-x:auto;font-size:12.5px;line-height:1.6;
  font-family:ui-monospace,SFMono-Regular,Menlo,monospace}
"""


def _sido_options() -> str:
    return "".join(f'<option value="{name}">{name}</option>' for name in regions.sido_names())


def _sigungu_map() -> str:
    data = {sido: [name for _code, name in rows]
            for sido, rows in regions.SIGUNGU_BY_SIDO.items()}
    return json.dumps(data, ensure_ascii=False)


def _situation_chips() -> str:
    keys = ["pregnant", "birth", "parenting", "multi_child", "no_home", "single_household",
            "single_parent", "jobseeker", "worker", "college_student", "disabled",
            "small_business", "farmer", "multicultural", "veteran"]
    out = []
    for key in keys:
        spec = conditions.SITUATIONS[key]
        out.append(
            f'<label><input type="checkbox" name="situation" value="{key}">'
            f'<span>{spec["label_ko"]}</span></label>'
        )
    return "".join(out)


def _income_options() -> str:
    labels = {
        "JA0201": "중위소득 50% 이하",
        "JA0202": "51~75%",
        "JA0203": "76~100%",
        "JA0204": "101~200%",
        "JA0205": "200% 초과",
    }
    return "".join(f'<option value="{code}">{label}</option>' for code, label in labels.items())


def _agent_industry_options() -> str:
    """대표인 리포트용 업종 선택지(작업 중인 별칭 기준)."""
    order = ("manufacturing", "retail", "food", "ict", "service", "construction",
             "logistics", "agri", "education", "health", "culture", "energy", "finance", "etc")
    options = [f'<option value="{slug}">{programs.INDUSTRY_LABELS[slug]}</option>'
               for slug in order if slug in programs.INDUSTRY_LABELS]
    options.append('<option value="창업">예비창업자(업종 미정)</option>')
    return "".join(options)


def _interest_checks() -> str:
    labels = {
        "small_business": "소상공인",
        "sme": "중소기업",
        "labor": "고용·노무",
        "finance_tax": "정책자금·세제",
    }
    return "".join(
        f'<label><input type="checkbox" name="interest" value="{key}">'
        f'<span>{label}</span></label>'
        for key, label in labels.items()
    )


def _entity_options() -> str:
    return "".join(
        f'<option value="{key}">{programs.ENTITY_LABELS[key]}</option>'
        for key in ("sole_proprietor", "small_business", "sme", "corporate", "venture",
                    "social_enterprise")
    )


def _industry_options() -> str:
    return "".join(
        f'<option value="{key}">{label}</option>'
        for key, label in programs.INDUSTRY_LABELS.items()
    )


def home_json_ld(root: str) -> str:
    """홈 구조화 데이터 — Organization · WebSite · WebApplication · FAQPage 를 @id 로 이어 붙인다.

    AI 검색·검색엔진이 "이 사이트가 무엇을 하는 곳인지"를 한 덩어리로 읽게 하고,
    같은 서비스가 여러 @type 으로 흩어져 서로 다른 사이트처럼 보이지 않게 한다.
    FAQPage 는 홈 화면 FAQ 카드와 같은 문장을 쓴다(`HOME_FAQ` 한 곳에서 생성).
    """
    graph: List[Dict[str, Any]] = [
        {
            "@type": "Organization",
            "@id": root + "/#org",
            "name": SERVICE_NAME,
            "url": root + "/",
            "sameAs": ["https://github.com/CLNS-KR/GRNT"],
        },
        {
            "@type": "WebSite",
            "@id": root + "/#website",
            "name": f"{SERVICE_NAME} — {SERVICE_TITLE_KO}",
            "url": root + "/",
            "inLanguage": "ko-KR",
            "publisher": {"@id": root + "/#org"},
            "potentialAction": {
                "@type": "SearchAction",
                "target": {"@type": "EntryPoint",
                           "urlTemplate": root + "/?q={search_term_string}"},
                "query-input": "required name=search_term_string",
            },
        },
        {
            "@type": "WebApplication",
            "@id": root + "/#app",
            "name": SERVICE_NAME,
            "url": root + "/",
            "applicationCategory": "FinanceApplication",
            "operatingSystem": "Web",
            "inLanguage": "ko-KR",
            "isAccessibleForFree": True,
            "offers": {"@type": "Offer", "price": "0", "priceCurrency": "KRW"},
            "description": (
                "한국 개인·창업 지원금 자격 사전 점검. 공개 자격 코드와 공고 신청자격으로 "
                "4단계 판정하고 사유·누락 정보·출처를 함께 보여 준다. 로그인 없음, 확정 판정 아님."
            ),
            "featureList": [
                "개인·가구 지원금 자격 판정(정부24 보조금24 자격 코드)",
                "창업·기업 지원사업 신청자격 판정(K-Startup·기업마당 구조화 요건)",
                "거래처 일괄 익명 매칭(세무·노무 사무소용, 상호·사업자번호 미사용)",
                "MCP(JSON-RPC 2.0) 툴 9종과 REST JSON 동시 제공",
            ],
            "isPartOf": {"@id": root + "/#website"},
            "publisher": {"@id": root + "/#org"},
            "sameAs": ["https://github.com/CLNS-KR/GRNT"],
        },
        {
            "@type": "FAQPage",
            "@id": root + "/#faq",
            "isPartOf": {"@id": root + "/#website"},
            "inLanguage": "ko-KR",
            "mainEntity": [
                {
                    "@type": "Question",
                    "name": question,
                    "acceptedAnswer": {"@type": "Answer", "text": answer},
                }
                for question, answer in HOME_FAQ
            ],
        },
    ]
    body = {"@context": "https://schema.org", "@graph": graph}
    return ('<script type="application/ld+json">'
            + json.dumps(body, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
            + "</script>")


def render_page(catalog_meta: Optional[Dict[str, Any]] = None) -> str:
    from . import static_files

    meta = catalog_meta or {}
    is_sample = str(meta.get("catalog_state") or "sample") != "synced"
    stats = meta.get("stats") or {}
    count = int(stats.get("services") or 0)
    personal = int(stats.get("personal") or 0)
    business = int(stats.get("business") or 0)
    generated = str(meta.get("generated_on") or "")[:10]
    # 샘플 데이터일 때만 첫 화면 위에 경고를 띄운다. 실데이터 기준일·건수는 화면을 가리지
    # 않도록 푸터의 한 줄(data-note)로 내린다.
    if is_sample:
        notice = (
            '<div class="notice" role="status"><strong>지금은 샘플 데이터로 동작합니다.</strong> '
            "구조·판정 규격은 실제 API와 같지만 금액·기한은 예시값입니다.</div>"
        )
        data_note = (
            "샘플 데이터 — 공공데이터포털 15113968·15125364·15157820 승인 뒤 "
            "<code>python -m subsidy_kr.sync_gov24 --sources all</code> 을 실행하면 실데이터로 바뀝니다."
        )
    else:
        notice = ""
        data_note = (
            f'실데이터 기준일 {generated or "미상"} · 제도 {count:,}건'
            f"(개인 {personal:,} · 창업·기업 {business:,}) · "
            '<a href="/v1/meta">데이터 상태</a>'
        )
    return PAGE_TEMPLATE.format(
        service_name=SERVICE_NAME,
        title=SERVICE_TITLE_KO,
        version=__version__,
        css=BASE_CSS,
        sido_options=_sido_options(),
        sigungu_map=_sigungu_map(),
        chips=_situation_chips(),
        income_options=_income_options(),
        entity_options=_entity_options(),
        industry_options=_industry_options(),
        agent_industry_options=_agent_industry_options(),
        interest_checks=_interest_checks(),
        notice=notice,
        data_note=data_note,
        guides_footer=guides.footer_html(),
        home_faq=_home_faq_html(),
        share_origin=static_files.base_url(),
        share_keys=",".join(SHARE_PARAM_KEYS),
        share_script=SHARE_SCRIPT,
        extra_script=ENTRY_SCRIPT + BATCH_SCRIPT + INQUIRY_SCRIPT,
        verification=site_verification.meta_tags(),
        json_ld=home_json_ld(static_files.base_url()),
    )


ENTRY_SCRIPT = """
(function(){
  // 가이드·공유 링크에서 넘어온 ?q=·?track=·?sido=·?sigungu= 로 폼을 미리 채우고 바로 조회한다.
  // 저장소·쿠키를 쓰지 않고 현재 주소만 읽는다. 개인식별·준식별 값은 링크에 담지 않는다.
  try{
    var params = new URLSearchParams(window.location.search || '');
    var track = params.get('track');
    if (track === 'personal' || track === 'business' || track === 'agent') {
      var radio = document.querySelector('input[name=track][value="' + track + '"]');
      if (radio) {
        radio.checked = true;
        radio.dispatchEvent(new Event('change', {bubbles: true}));
      }
    }
    var sidoSelect = document.getElementById('sido');
    var sigunguSelect = document.getElementById('sigungu');
    var sido = params.get('sido');
    var sigungu = params.get('sigungu');
    if (sidoSelect && sido) {
      sidoSelect.value = sido;
      // 시·군·구 목록은 시·도 change 리스너가 다시 채운다.
      if (sidoSelect.value === sido) {
        sidoSelect.dispatchEvent(new Event('change', {bubbles: true}));
      } else {
        sidoSelect.value = '';
      }
    }
    if (sigunguSelect && sigungu && sidoSelect && sidoSelect.value) {
      sigunguSelect.value = sigungu;
      if (sigunguSelect.value !== sigungu) { sigunguSelect.value = ''; }
    }
    var q = params.get('q');
    var keyword = document.getElementById('keyword');
    var form = document.getElementById('check');
    if (keyword && form) {
      if (q) { keyword.value = q; }
      if (q || (sidoSelect && sidoSelect.value)) {
        form.dispatchEvent(new Event('submit', {cancelable: true}));
      }
    }
  }catch(error){}
})();
"""

BATCH_SCRIPT = """
(function(){
  var box = document.getElementById('batch-csv');
  if (!box) { return; }
  var runBtn = document.getElementById('batch-run');
  var statusEl = document.getElementById('batch-status');
  var sumEl = document.getElementById('batch-summary');
  var noteEl = document.getElementById('batch-note');
  var actionsEl = document.getElementById('batch-actions');
  var previewEl = document.getElementById('batch-preview');
  var last = null;

  function mk(tag, cls, text){
    var node = document.createElement(tag);
    if (cls) { node.className = cls; }
    if (text !== undefined) { node.textContent = text; }
    return node;
  }

  function download(name, text, type){
    var blob = new Blob([text], {type: type || 'text/plain;charset=utf-8'});
    var url = URL.createObjectURL(blob);
    var anchor = document.createElement('a');
    anchor.href = url; anchor.download = name;
    document.body.appendChild(anchor); anchor.click(); document.body.removeChild(anchor);
    setTimeout(function(){ URL.revokeObjectURL(url); }, 10000);
  }

  function openReport(hash){
    if (!last || !last.report_html) { return; }
    var url = URL.createObjectURL(new Blob([last.report_html], {type: 'text/html'}));
    window.open(url + (hash || ''), '_blank', 'noopener');
    setTimeout(function(){ URL.revokeObjectURL(url); }, 60000);
  }

  function renderBatch(result){
    last = result;
    sumEl.innerHTML = ''; previewEl.innerHTML = ''; actionsEl.innerHTML = '';
    var summary = result.summary || {};
    [['거래처', (summary.clients || 0) + '곳'],
     ['추천 공고', (summary.matches || 0) + '건'],
     ['7일 내 마감 포함', (summary.clients_with_urgent || 0) + '곳'],
     ['후보 없음', (summary.no_match || 0) + '곳'],
     ['처리', (summary.elapsed_ms || 0) + 'ms']].forEach(function(pair){
      sumEl.appendChild(mk('span', null, pair[0] + ' ' + pair[1]));
    });
    (summary.exclusion_top_ko || []).slice(0, 2).forEach(function(line){
      sumEl.appendChild(mk('span', null, '탈락 주요 사유 ' + line));
    });

    var anonymity = result.anonymity || {};
    var dropped = anonymity.identity_columns_dropped || [];
    noteEl.hidden = false;
    noteEl.textContent = (anonymity.note_ko || '')
      + (dropped.length ? ' 버린 열: ' + dropped.join(', ') + '.' : '');

    var actions = [
      ['1페이지 요약 열기(인쇄·PDF)', function(){ openReport('#print'); }, 'a'],
      ['요약 HTML 다운로드', function(){
         if (last && last.report_html) { download('batch-client-reports.html', last.report_html, 'text/html;charset=utf-8'); }
       }, 'button'],
      ['CSV 다운로드', function(){
         if (last && last.csv) { download('grnt-batch-summary.csv', last.csv, 'text/csv;charset=utf-8'); }
       }, 'button']
    ];
    actions.forEach(function(spec){
      var node = mk(spec[2], null, spec[0]);
      if (spec[2] === 'a') { node.href = '#'; }
      node.addEventListener('click', function(event){
        if (spec[2] === 'a') { event.preventDefault(); }
        spec[1]();
      });
      actionsEl.appendChild(node);
    });
    actionsEl.hidden = false;

    var clients = result.clients || [];
    clients.slice(0, 20).forEach(function(client){
      var conditions = client.conditions || {};
      var region = (conditions.region || {}).label || '전국';
      var employees = (conditions.employees === null || conditions.employees === undefined)
        ? '미입력' : conditions.employees + '명';
      var details = mk('details', 'batch-client');
      var extras = (conditions.employment_labels_ko || []).map(function(label){
        return '고용 ' + label;
      });
      if (conditions.entity_label) { extras.push(conditions.entity_label); }
      if (conditions.industry_terms && conditions.industry_terms.length) {
        extras.push(conditions.industry_terms.join('/'));
      }
      details.appendChild(mk('summary', null,
        client.client_ref + ' · ' + (conditions.industry_label || '업종 미지정')
        + ' · 상시 ' + employees + ' · ' + region
        + ' · ' + (client.matches || []).length + '건'
        + (extras.length ? ' · ' + extras.join(' · ') : '')
        + (client.label ? ' · ' + client.label : '')));
      (client.matches || []).forEach(function(match){
        details.appendChild(mk('p', null,
          (match.d_day || '') + ' [' + (match.category_label || '') + '] ' + (match.name || '')
          + ' — ' + ((match.verdict || {}).label_ko || '')));
        var fit = ((match.fit || {}).reasons_ko || []).slice(0, 2);
        if (fit.length) { details.appendChild(mk('p', 'hint', '근거: ' + fit.join(', '))); }
      });
      var exclusions = client.exclusions || {};
      if ((exclusions.by_reason || []).length) {
        details.appendChild(mk('p', 'hint', '탈락 사유: '
          + exclusions.by_reason.slice(0, 3).map(function(row){
              return row.label_ko + ' ' + row.count;
            }).join(' · ')));
      }
      (client.notes_ko || []).forEach(function(note){
        details.appendChild(mk('p', null, '확인: ' + note));
      });
      previewEl.appendChild(details);
    });
    if (clients.length > 20) {
      previewEl.appendChild(mk('p', 'hint',
        '미리보기는 20곳까지입니다. 전체 요약은 위의 1페이지 요약·CSV로 받으세요.'));
    }
    if (!clients.length) {
      previewEl.appendChild(mk('p', 'hint', '거래처가 없습니다. CSV를 확인해 주세요.'));
    }
  }

  document.getElementById('batch-sample').addEventListener('click', function(){
    fetch('/v1/batch-match/sample.csv').then(function(response){ return response.text(); })
      .then(function(text){
        box.value = text.trim();
        statusEl.textContent = '샘플 5곳을 채웠습니다. 상호·사업자번호 열이 있어도 버려집니다.';
      }).catch(function(){
        statusEl.textContent = '샘플을 불러오지 못했습니다. 직접 붙여 넣어 주세요.';
      });
  });

  document.getElementById('batch-download-sample').addEventListener('click', function(){
    var anchor = document.createElement('a');
    anchor.href = '/v1/batch-match/sample.csv';
    anchor.download = 'grnt-batch-sample.csv';
    document.body.appendChild(anchor); anchor.click(); document.body.removeChild(anchor);
  });

  runBtn.addEventListener('click', function(){
    var csv = box.value.trim();
    if (!csv) {
      statusEl.textContent = 'CSV를 붙여 넣거나 샘플 CSV를 채워 주세요.';
      return;
    }
    runBtn.disabled = true;
    statusEl.textContent = '거래처를 매칭하는 중…';
    var payload = {
      csv: csv,
      top_n: document.getElementById('batch-top5').checked ? 5 : 3,
      allow_labels: document.getElementById('batch-labels').checked
    };
    fetch('/v1/batch-match', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify(payload)
    }).then(function(response){
      return response.json().then(function(body){ return {ok: response.ok, body: body}; });
    }).then(function(out){
      if (!out.body.ok) { throw new Error(out.body.message || out.body.error || 'error'); }
      statusEl.textContent = '';
      renderBatch(out.body.result || out.body);
      document.getElementById('batch-card').scrollIntoView({behavior:'smooth', block:'start'});
    }).catch(function(error){
      statusEl.textContent = '매칭하지 못했습니다(' + error.message
        + '). CSV 열 이름·거래처 수(최대 300곳)를 확인해 주세요.';
    }).finally(function(){
      runBtn.disabled = false;
    });
  });
})();
"""

# 사전 신청·문의 — 푸터 위 미니 카드. 연락처는 입력한 그대로 서버로 보내고, 응답에서는
# 되돌려 받지 않는다(접수번호만 표시). 브라우저 저장소는 쓰지 않는다.
INQUIRY_SCRIPT = """
(function(){
  var send = document.getElementById('inquiry-send');
  if (!send) { return; }
  var contactEl = document.getElementById('inquiry-contact');
  var topicEl = document.getElementById('inquiry-topic');
  var messageEl = document.getElementById('inquiry-message');
  var statusEl = document.getElementById('inquiry-status');

  function say(text){ statusEl.textContent = text; }

  // 무료 베타·소개 글 유입 태그(0.4.4) — ?cohort=beta_pilot 로 들어온 링크만 문의에 붙인다.
  // 서버와 같은 규칙(영문 소문자·숫자와 . _ : -, 40자)을 먼저 확인해, 잘못된 값이면 보내지 않는다.
  function cohortTag(){
    try {
      var value = String(new URLSearchParams(location.search).get('cohort') || '').trim().toLowerCase();
      return /^[a-z0-9][a-z0-9._:-]{0,39}$/.test(value) ? value : '';
    } catch (e) { return ''; }
  }

  function send_inquiry(){
    var contact = String(contactEl.value || '').replace(/\\s+/g, ' ').trim();
    var message = String(messageEl.value || '').trim();
    if (contact.length < 3) {
      say('회신받을 연락처를 3자 이상 적어 주세요.');
      contactEl.focus();
      return;
    }
    if (contact.length > 120) {
      say('연락처는 120자까지 쓸 수 있습니다.');
      return;
    }
    if (message.length > 500) {
      say('문의 내용은 500자까지 쓸 수 있습니다.');
      return;
    }
    send.disabled = true;
    say('접수 중…');
    fetch('/v1/inquiry', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({contact: contact, topic: topicEl.value, message: message,
                            cohort: cohortTag()})
    }).then(function(response){
      return response.json().then(function(body){ return {ok: response.ok, body: body}; })
        .catch(function(){ return {ok: false, body: {}}; });
    }).then(function(out){
      var data = out.body || {};
      if (!out.ok || !data.ok) {
        throw new Error(data.message_ko || data.error || 'HTTP 오류');
      }
      say(data.duplicate
        ? '이미 접수된 내용입니다. 남겨 주신 연락처로 회신드립니다.'
        : '접수됐습니다(접수번호 ' + (data.receipt || '-') + '). 남겨 주신 연락처로 회신드립니다.');
      contactEl.value = '';
      messageEl.value = '';
    }).catch(function(error){
      say('접수하지 못했습니다(' + error.message + '). 잠시 뒤 다시 시도해 주세요.');
    }).finally(function(){
      send.disabled = false;
    });
  }

  send.addEventListener('click', send_inquiry);
  messageEl.addEventListener('keydown', function(event){
    if (event.key === 'Enter' && (event.metaKey || event.ctrlKey)) {
      event.preventDefault();
      send_inquiry();
    }
  });
})();
"""

# 결과 공유에 담는 쿼리 파라미터 — 개인식별·준식별 값(출생연도·소득구간·자녀 연도 등)은
# 링크에 넣지 않는다. 이 목록이 곧 링크에 들어가는 유일한 키다.
SHARE_PARAM_KEYS = ("track", "sido", "sigungu", "q")

# 판정 결과 공유·복사 — 짧은 브리지로 결과 데이터만 받고 나머지는 스스로 한다.
# (템플릿이 str.format 이라 이 블록은 일반 문자열로 두고 `{share_script}` 로 끼운다.)
SHARE_SCRIPT = """
(function(){
  var bar = document.getElementById('share-bar');
  if (!bar) { return; }
  var flash = document.getElementById('share-flash');
  var origin = (bar.getAttribute('data-origin') || 'https://grnt-kr.onrender.com').replace(/[/]+$/, '');
  var keys = (bar.getAttribute('data-keys') || 'track,sido,sigungu,q').split(',');
  var summaryBtn = document.getElementById('copy-summary');
  var linkBtn = document.getElementById('copy-link');
  var LABELS = {
    eligible_likely: '받을 가능성 높음',
    check_needed: '조건 확인 필요',
    insufficient_info: '정보 부족'
  };
  var last = null;
  var flashTimer = null;

  function trackValue(){
    var picked = document.querySelector('input[name=track]:checked');
    return picked ? picked.value : 'personal';
  }

  function trackLabel(track){
    if (track === 'business') { return '창업·기업 트랙'; }
    if (track === 'agent') { return '사업자·대리인 리포트'; }
    return '개인·가구 트랙';
  }

  function num(value){
    var n = Number(value);
    if (!isFinite(n)) { return '0'; }
    return String(n).replace(/\\B(?=(\\d{3})+(?!\\d))/g, ',');
  }

  function fieldValue(id){
    var node = document.getElementById(id);
    return node ? String(node.value || '').trim() : '';
  }

  function rowLine(row, index){
    var app = row.application || {};
    var deadline = app.deadline || {};
    var bits = [];
    if (row.agency) { bits.push(row.agency); }
    var when = deadline.label_ko || app.deadline_text || '';
    if (when) { bits.push(when); }
    return index + '. ' + (row.name || '이름 미기재') + (bits.length ? ' — ' + bits.join(' · ') : '');
  }

  function pickRows(rows){
    var likely = [], check = [];
    (rows || []).forEach(function(row){
      var code = row.verdict && row.verdict.code;
      if (code === 'eligible_likely' && likely.length < 5) { likely.push(row); }
      else if (code === 'check_needed' && check.length < 5) { check.push(row); }
    });
    // 받을 가능성 높음이 3건 미만이면 조건 확인 필요로 채워 3~5건을 만든다.
    var keep = Math.max(0, Math.min(check.length, 5 - likely.length, 3 - likely.length));
    return {likely: likely, check: check.slice(0, keep)};
  }

  function summaryText(){
    var result = (last && last.result) || {};
    var rows = result.results || [];
    var counts = result.counts || {};
    var lines = ['[GRNT 지원금 판정 요약]'];
    lines.push('트랙: ' + trackLabel(result.track || trackValue()));
    var head = '대조: 제도 ' + num(result.scanned) + '건';
    ['eligible_likely', 'check_needed', 'insufficient_info'].forEach(function(code){
      var count = Number(counts[code] || 0);
      if (count > 0) { head += ' · ' + LABELS[code] + ' ' + num(count) + '건'; }
    });
    lines.push(head);
    if (result.closed_hidden) {
      lines.push('지난 공고 ' + num(result.closed_hidden) + '건은 빼고 봤습니다.');
    }
    var picks = pickRows(rows);
    if (picks.likely.length) {
      lines.push('');
      lines.push('[' + LABELS.eligible_likely + ']');
      picks.likely.forEach(function(row, index){ lines.push(rowLine(row, index + 1)); });
    }
    if (picks.check.length) {
      lines.push('');
      lines.push('[' + LABELS.check_needed + ']');
      picks.check.forEach(function(row, index){ lines.push(rowLine(row, index + 1)); });
    }
    if (!picks.likely.length && !picks.check.length) {
      lines.push('');
      lines.push('지금 조건으로는 올라온 후보가 없습니다. 지역·소득구간·상황을 바꿔 다시 확인해 보세요.');
    }
    lines.push('');
    lines.push('출처: ' + origin);
    lines.push('이름·주민등록번호 없이 조건만으로 확인한 사전 점검입니다. 확정 판정이 아니며 '
      + '최종 확인은 공고문·주관기관에서 하세요.');
    return lines.join('\\n');
  }

  function shareUrl(){
    var values = {
      track: trackValue(),
      sido: fieldValue('sido'),
      sigungu: fieldValue('sigungu'),
      q: fieldValue('keyword')
    };
    var params = [];
    keys.forEach(function(key){
      var value = values[key];
      if (value === undefined || value === null || value === '') { return; }
      params.push(encodeURIComponent(key) + '=' + encodeURIComponent(String(value)));
    });
    return origin + '/' + (params.length ? '?' + params.join('&') : '');
  }

  function legacyCopy(text){
    var area = document.createElement('textarea');
    area.value = text;
    area.setAttribute('readonly', '');
    area.style.position = 'fixed';
    area.style.top = '-1000px';
    area.style.opacity = '0';
    document.body.appendChild(area);
    var copied = false;
    try {
      area.select();
      area.setSelectionRange(0, area.value.length);
      copied = document.execCommand('copy');
    } catch (error) {
      copied = false;
    }
    document.body.removeChild(area);
    return copied;
  }

  function say(message, isError){
    if (!flash) { return; }
    flash.textContent = message;
    flash.className = isError ? 'share-flash is-error' : 'share-flash';
    if (flashTimer) { clearTimeout(flashTimer); }
    flashTimer = setTimeout(function(){ flash.textContent = ''; }, 2600);
  }

  function copyText(text, okMessage){
    var done = function(copied){
      if (copied) { say(okMessage, false); } else { say('복사하지 못했습니다. 길게 눌러 직접 복사해 주세요.', true); }
    };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(function(){ done(true); }, function(){ done(legacyCopy(text)); });
    } else {
      done(legacyCopy(text));
    }
  }

  if (summaryBtn) {
    summaryBtn.addEventListener('click', function(){
      if (!last || !last.result) {
        say('먼저 조건을 넣어 판정을 해 주세요.', true);
        return;
      }
      copyText(summaryText(), '결과 요약 복사됨 ✓');
    });
  }

  if (linkBtn) {
    linkBtn.addEventListener('click', function(){
      copyText(shareUrl(), '조건 링크 복사됨 ✓');
    });
  }

  // 판정 화면이 결과를 그릴 때마다 최신 데이터를 넘겨받는다(저장 없음, 메모리만).
  window.GRNT_SHARE = {
    update: function(data){ last = data || null; },
    summary: function(){ return summaryText(); },
    url: function(){ return shareUrl(); }
  };
})();
"""

PAGE_TEMPLATE = """<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light dark">
<title>{service_name} · {title}</title>
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='8' fill='%231c5bd8'/%3E%3Ctext x='16' y='23' font-size='16' font-weight='700' fill='white' text-anchor='middle' font-family='sans-serif'%3EG%3C/text%3E%3C/svg%3E">
<meta name="description" content="나이·거주지·소득구간·상황, 또는 사업자 조건(예비창업·업력·소상공인·중소기업)만 고르면 개인 지원금과 창업·기업 지원사업 후보와 근거를 30초 안에 정리합니다. 로그인 없음, 주민등록번호 없음, 판정 입력은 서버에 저장하지 않음. 확정 판정이 아닌 사전 점검입니다.">
<meta property="og:type" content="website">
<meta property="og:title" content="GRNT — 개인·창업 통합 지원금 판정기">
<meta property="og:description" content="Grants, simplified. 개인 복지 지원금과 창업·소상공인·기업 지원사업을 한 화면에서 조건별로 판정합니다. 로그인 없이 30초.">
<meta property="og:locale" content="ko_KR">
<meta property="og:url" content="{share_origin}/">
<meta property="og:image" content="{share_origin}/static/og.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="GRNT — 내가 받을 수 있는 지원금, 30초 확인">
<meta name="twitter:card" content="summary_large_image">
<link rel="canonical" href="{share_origin}/">
<meta name="robots" content="index,follow">
{verification}{json_ld}
<style>{css}</style>
</head>
<body>
<div class="wrap">
  <header class="top">
    <div class="mark" aria-hidden="true">G</div>
    <div class="brand-name">{service_name}</div>
  </header>
  {notice}

  <main>
    <section class="hero">
      <h1>내 조건에 맞는 정부·지자체 지원금 3초 만에 찾기</h1>
      <p>지역과 조건 몇 개만 고르면 됩니다. 로그인·주민등록번호 없이 무료.</p>
    </section>

    <section class="card" id="search-card">
      <form id="check" autocomplete="off">
        <div class="track" role="radiogroup" aria-label="대상 선택">
          <label><input type="radio" name="track" value="personal" checked><span>개인·가구</span></label>
          <label><input type="radio" name="track" value="business"><span>소상공인·기업</span></label>
        </div>

        <div class="row2">
          <label class="field">
            <span class="lab">지역</span>
            <select id="sido" name="sido">
              <option value="">전국</option>
              {sido_options}
            </select>
          </label>
          <label class="field" id="sigungu-field" hidden>
            <span class="lab">시·군·구</span>
            <select id="sigungu" name="sigungu"><option value="">전체</option></select>
          </label>
        </div>

        <label class="field">
          <span class="lab">찾고 싶은 지원금 <span class="opt">선택</span></span>
          <input type="text" id="keyword" name="keyword" class="big"
                 placeholder="예: 청년 월세, 출산, 소상공인">
        </label>

        <button class="primary big" type="submit" id="run">지원금 찾기</button>

        <div class="examples">
          <span>이렇게 찾아보세요</span>
          <button type="button" data-kw="청년 월세" data-track="personal">청년 월세</button>
          <button type="button" data-kw="출산" data-track="personal">출산·육아</button>
          <button type="button" data-kw="소상공인" data-track="business">소상공인</button>
        </div>

        <details class="more-conditions" id="more-conditions">
          <summary>세부 조건 더 고르기 <span id="more-extra">나이·소득·상황</span></summary>
          <div class="grid" id="personal-fields">
            <label class="field">
              <span class="lab">출생연도</span>
              <input type="number" id="birth_year" name="birth_year" inputmode="numeric"
                     min="1900" max="2026" step="1" placeholder="예: 1992">
            </label>
            <div class="field">
              <span class="lab">성별 <span class="opt">성별 제한 사업용</span></span>
              <div class="seg">
                <label><input type="radio" name="sex" value="male"><span>남성</span></label>
                <label><input type="radio" name="sex" value="female"><span>여성</span></label>
              </div>
            </div>
            <label class="field">
              <span class="lab">가구원 수</span>
              <select id="household_size" name="household_size">
                <option value="">선택 안 함</option>
                <option>1</option><option>2</option><option>3</option><option>4</option>
                <option>5</option><option>6</option><option>7</option><option>8</option>
              </select>
            </label>
            <label class="field">
              <span class="lab">가구 소득</span>
              <select id="income_band" name="income_band">
                <option value="">모르겠음</option>
                {income_options}
              </select>
            </label>
            <div class="field full">
              <span class="lab">해당하는 상황 <span class="opt">복수 선택</span></span>
              <div class="chips" id="chips">{chips}</div>
            </div>
            <label class="field full">
              <span class="lab">자녀 출생연도 <span class="opt">아동 대상 제도용</span></span>
              <input type="text" id="children_years" name="children_years"
                     placeholder="예: 2024, 2026">
            </label>
          </div>
          <div class="grid" id="biz-fields" hidden>
            <label class="field">
              <span class="lab">창업 상태</span>
              <select id="biz_status" name="biz_status">
                <option value="">선택 안 함</option>
                <option value="pre">예비창업자(사업자등록 전)</option>
                <option value="operating">사업자등록 후 운영 중</option>
              </select>
            </label>
            <label class="field">
              <span class="lab">업력 <span class="opt">년</span></span>
              <input type="number" id="biz_years" name="biz_years" inputmode="numeric"
                     min="0" max="60" step="1" placeholder="예: 2">
            </label>
            <label class="field">
              <span class="lab">기업 규모·형태</span>
              <select id="biz_entity" name="biz_entity">
                <option value="">선택 안 함</option>
                {entity_options}
              </select>
            </label>
            <label class="field">
              <span class="lab">업종</span>
              <select id="biz_industry" name="biz_industry">
                <option value="">선택 안 함</option>
                {industry_options}
              </select>
            </label>
          </div>
          <label class="check-line">
            <input type="checkbox" id="include_closed"> 지난(마감) 공고도 함께 보기
          </label>
        </details>

        <p class="alt-track">
          <label><input type="radio" name="track" value="agent"><span>세무·노무 담당자세요? 거래처 리포트 만들기</span></label>
        </p>
        <div class="status" id="status" role="status" aria-live="polite"></div>
      </form>
    </section>

    <section class="card" id="results-card" hidden>
      <div class="summary" id="summary"></div>
      <div class="share-bar" id="share-bar" data-origin="{share_origin}" data-keys="{share_keys}">
        <button type="button" id="copy-summary">결과 요약 복사</button>
        <button type="button" id="copy-link">조건 링크 복사</button>
        <span class="share-flash" id="share-flash" role="status" aria-live="polite"></span>
      </div>
      <p class="sub" id="results-sub"></p>
      <div class="counts" id="counts"></div>
      <div id="results"></div>
      <div class="more-row"><button class="ghost" type="button" id="more-results" hidden>더 보기</button></div>
      <p class="foot" id="results-foot"></p>
    </section>

    <section class="card" id="agent-card" hidden>
      <h2>거래처 리포트</h2>
      <p class="sub">거래처 한 곳의 업종·규모·지역만으로 지금 신청할 만한 공고를 골라 표로 정리합니다.
      표는 세무·노무 담당자가 그대로 인쇄해 전달할 수 있습니다.</p>
      <div class="grid" id="agent-fields">
        <label class="field">
          <span class="lab">업종</span>
          <select id="agent_industry">
            <option value="">선택 안 함</option>
            {agent_industry_options}
          </select>
        </label>
        <label class="field">
          <span class="lab">상시근로자 수</span>
          <input type="number" id="agent_employees" inputmode="numeric" min="0" max="100000"
                 step="1" placeholder="예: 3">
          <span class="hint">대표자 제외 · 월 60시간 미만 제외</span>
        </label>
        <label class="field">
          <span class="lab">연매출 <span class="opt">억 원</span></span>
          <input type="number" id="agent_revenue_eok" inputmode="decimal" min="0" step="0.1"
                 placeholder="예: 2">
        </label>
        <label class="field">
          <span class="lab">업력 <span class="opt">년</span></span>
          <input type="number" id="agent_years" inputmode="numeric" min="0" max="60"
                 step="1" placeholder="예: 4">
        </label>
        <label class="field">
          <span class="lab">기업 형태</span>
          <select id="agent_entity">
            <option value="">자동</option>
            {entity_options}
          </select>
        </label>
        <label class="field">
          <span class="lab">사업자 상태</span>
          <select id="agent_status">
            <option value="operating">사업자등록 후 운영 중</option>
            <option value="pre">예비창업자(사업자등록 전)</option>
          </select>
        </label>
        <div class="field full">
          <span class="lab">볼 묶음 <span class="opt">비우면 전체</span></span>
          <div class="chips" id="interest-chips">{interest_checks}</div>
        </div>
      </div>
      <div class="actions">
        <button class="primary" type="button" id="agent-run">거래처 리포트 만들기</button>
      </div>
    </section>

    <section class="card" id="report-card" hidden>
      <h2>거래처 리포트</h2>
      <p class="sub" id="report-sub"></p>
      <div class="report-actions" id="report-actions"></div>
      <div class="report-sum" id="report-sum"></div>
      <div class="report-size" id="report-size" hidden></div>
      <div id="report-body"></div>
      <p class="foot" id="report-foot"></p>
    </section>

    <section class="card" id="how">
      <h2>이 판정은 어떻게 하나요</h2>
      <p class="sub"><strong>개인·가구</strong>는 정부24 <strong>보조금24</strong>가 제도마다 공개한
      <strong>자격 코드</strong>(연령·성별·중위소득 구간·생애·가구·직업)를 제 조건과 대조합니다.
      <strong>창업·소상공인·기업</strong>은 <strong>K-Startup</strong>·<strong>기업마당</strong> 공고의
      구조화된 신청자격(업력·연령·지역·대상·성별)을 대조합니다. AI가 문장을 읽고 추측하지 않습니다.</p>
      <div class="links">
        <a href="/s/">주제별 지원금</a>
        <a href="/regions/">시·도별 지원금</a>
        <a href="/guides/">자주 묻는 지원금 질문</a>
        <a href="/v1/meta">데이터 상태</a>
        <a href="/v1/stats">익명 사용 통계</a>
        <a href="/llms.txt">AI·개발자용 안내</a>
      </div>
      <p class="sub" style="margin-top:14px"><strong>창업·소상공인</strong>이라면 지원금을 받기 전에 걸리는 규제를
      같이 보세요. <strong>프랜차이즈</strong>는 공정위 정보공개서로 브랜드별 평균매출·폐점률·법 위반 이력을
      <a href="https://frnc.onrender.com/" target="_blank" rel="noopener noreferrer">FRNC 프랜차이즈 창업 리스크 체크</a>에서,
      <strong>수입·유통</strong>은 통관 요건·인증·식약처 이력을
      <a href="https://clns-kr.onrender.com/" target="_blank" rel="noopener noreferrer">CLNS 수입·유통 규제 체크</a>에서
      무료로 확인할 수 있습니다.</p>
    </section>

    <section class="card" id="batch-card">
      <details class="block">
        <summary>세무·노무사용 거래처 일괄 매칭 (익명 CSV)</summary>
        <div class="block-body">
          <p class="sub">거래처 50~300곳을 한 번에 올리면 거래처마다 지금 신청할 만한 공고 3~5건을 골라
          <strong>1페이지 요약(인쇄·PDF)</strong>과 <strong>CSV</strong>로 정리합니다. 한 곳씩 돌리는
          &lsquo;거래처 리포트&rsquo;와 같은 판정 규격을 씁니다.</p>
          <p class="anon"><strong>상호명·사업자번호는 서버 매칭에 쓰지 않고 조건 코드만 처리합니다.</strong><br>
          상호·사업자번호·대표자·연락처·이메일·상세주소 열은 <strong>값을 읽지 않고 버립니다</strong>
          (열 이름만 응답에 남김). 결과는 익명 코드 <code>client_ref</code> 기준이라, 원본 파일에서
          VLOOKUP 으로 다시 붙이면 됩니다.</p>
          <label class="field" style="margin-top:14px">
            <span class="lab">거래처 CSV</span>
            <textarea id="batch-csv" rows="8" spellcheck="false"
              placeholder="client_ref,industry,industry_keyword,entity,employment,employees_bracket,revenue_bracket,business_age_years,region&#10;C-001,음식숙박,한식,소상공인,청년,5인 미만,1억~2억,4,인천광역시 서구"></textarea>
            <span class="hint">열 이름은 한글도 됩니다(거래처코드·업종·업종키워드·기업형태·고용이슈·직원수구간·
            연매출·업력·지역·비고). 매출은 <code>revenue_krw</code>(원) 또는 <code>revenue_bracket</code>(구간) 중
            하나로 주세요.</span>
          </label>
          <div class="actions">
            <button class="ghost" type="button" id="batch-sample">샘플 CSV 채우기</button>
            <button class="ghost" type="button" id="batch-download-sample">샘플 CSV 다운로드</button>
            <button class="primary" type="button" id="batch-run">거래처 일괄 매칭</button>
          </div>
          <div class="links">
            <label class="check-line"><input type="checkbox" id="batch-labels"> note 열을 표시용 라벨로 함께 보기</label>
            <label class="check-line"><input type="checkbox" id="batch-top5" checked> 거래처당 5건(해제 시 3건)</label>
          </div>
          <div class="status" id="batch-status" role="status" aria-live="polite"></div>
          <div class="report-sum" id="batch-summary"></div>
          <p class="hint" id="batch-note" hidden></p>
          <div class="report-actions" id="batch-actions" hidden></div>
          <div id="batch-preview"></div>
        </div>
      </details>
    </section>

    {guides_footer}

    {home_faq}

    <section class="card" id="siblings">
      <h2>같이 쓰는 서비스</h2>
      <p class="sub">같은 팀이 무료로 운영하는 두 도구입니다. 세 서비스 모두 회원가입·결제가 없고,
      판정은 정부·공정위가 공개한 원본 자료로만 합니다.</p>
      <div class="links">
        <a href="https://clns-kr.onrender.com/" target="_blank" rel="noopener noreferrer"><strong>CLNS</strong> — 수입·유통 규제 체크</a>
        <a href="https://frnc.onrender.com/" target="_blank" rel="noopener noreferrer"><strong>FRNC</strong> — 프랜차이즈 창업 리스크 체크</a>
      </div>
    </section>

    <section class="card inquiry" id="inquiry-card">
      <h2>세무·노무사 리포트 · 대량 매칭 문의 <span class="tag">선택</span></h2>
      <p class="sub">거래처 수십~수백 곳을 한 번에 돌리는 <strong>일괄 익명 매칭</strong>이나
      <strong>API·MCP 연동</strong>을 사무소 업무에 붙이는 방법을 묻는 곳입니다.
      남겨 주신 연락처로만 회신합니다.</p>
      <div class="row">
        <label class="field">
          <span class="lab">연락처 <span class="opt">이메일 또는 전화</span></span>
          <input type="text" id="inquiry-contact" name="contact" maxlength="120"
                 autocomplete="off" placeholder="회신받을 이메일 또는 연락처">
        </label>
        <label class="field">
          <span class="lab">문의 유형</span>
          <select id="inquiry-topic" name="topic">
            <option value="batch_report">거래처 리포트·대량 매칭</option>
            <option value="api_mcp">API·MCP 연동</option>
            <option value="other">그 밖의 문의</option>
          </select>
        </label>
      </div>
      <label class="field">
        <span class="lab">문의 내용 <span class="opt">선택 · 500자</span></span>
        <textarea id="inquiry-message" name="message" rows="3" maxlength="500"
          placeholder="예: 거래처 80곳을 매달 돌리고 싶습니다. CSV 형식과 결과 전달 방법이 궁금합니다."></textarea>
      </label>
      <div class="actions">
        <button class="primary" type="button" id="inquiry-send">문의 접수</button>
      </div>
      <div class="status" id="inquiry-status" role="status" aria-live="polite"></div>
      <p class="inquiry-note">연락처는 회신 목적으로만 서버에 보관하고(최대 180일),
      <a href="/v1/stats">사용 통계</a>에는 넣지 않습니다.</p>
    </section>

    <p class="data-note">{data_note}</p>

    <p class="foot">
      <strong>같이 쓰는 서비스</strong> —
      <a href="https://clns-kr.onrender.com/" target="_blank" rel="noopener noreferrer">CLNS 수입·유통 규제 체크</a> ·
      <a href="https://frnc.onrender.com/" target="_blank" rel="noopener noreferrer">FRNC 프랜차이즈 창업 리스크 체크</a>
      <br>
      개인정보 — 판정 입력으로는 이름·주민등록번호·전화번호를 받지 않고, 입력한 나이·지역·소득구간·사업자
      조건은 판정 계산에만 쓰고 <strong>서버에 저장하지 않습니다</strong>(브라우저 저장소도 쓰지 않음).
      <br>
      한계 — 공개 데이터 기반 사전 점검이며 수급·선정 자격을 <strong>확정하지 않습니다</strong>. 최종 판단은
      소관기관 심사입니다.
      <br>
      <a href="/privacy">개인정보 처리방침</a> ·
      <a href="/terms">이용약관</a> · <a href="/about">서비스 소개</a> · v{version}
    </p>
    <details class="privacy-more">
      <summary>개인정보·통계에 남는 것 자세히</summary>
      <p>서버에는 툴 이름과 판정 등급의 <em>익명 일별 횟수</em>만 남습니다. 결과가 <strong>0건으로 끝난
      검색어</strong>만, 지역명·연락처·숫자를 지운 30자 이내 형태로 남겨 다음 데이터 확충에 씁니다.
      <a href="/v1/stats">남기는 항목 보기</a><br>
      예외는 위의 <strong>문의 카드</strong> 하나입니다 — 거기 적어 보낸 연락처는 회신 목적만으로
      따로 보관하고(최대 180일), 이 통계에는 건수도 넣지 않습니다.<br>
      재산·거주기간 등 코드로 표현되지 않은 요건과 지자체 원본 공백, 공고문의 서술형 요건은
      &lsquo;확인 필요&rsquo;로 표시합니다. 창업·기업 사업의 &lsquo;받을 가능성 높음&rsquo;은 신청자격
      충족을 뜻하고, 선정은 평가·경쟁으로 결정됩니다.</p>
    </details>
  </main>
</div>
<script>
(function(){{
  var SIGUNGU = {sigungu_map};
  var sido = document.getElementById('sido');
  var sigungu = document.getElementById('sigungu');
  var sigunguField = document.getElementById('sigungu-field');

  function resetSigungu(){{
    var list = SIGUNGU[sido.value] || [];
    sigungu.innerHTML = '<option value="">전체</option>';
    list.forEach(function(name){{
      var option = document.createElement('option');
      option.value = name; option.textContent = name;
      sigungu.appendChild(option);
    }});
    // 시·도를 고르기 전에는 시·군·구 칸을 숨긴다 — 첫 화면은 '지역' 한 칸만.
    sigunguField.hidden = !sido.value;
  }}
  sido.addEventListener('change', resetSigungu);
  resetSigungu();

  function currentTrack(){{
    var picked = document.querySelector('input[name=track]:checked');
    return picked ? picked.value : 'personal';
  }}
  function applyTrack(){{
    var track = currentTrack();
    document.getElementById('personal-fields').hidden = track !== 'personal';
    document.getElementById('biz-fields').hidden = track !== 'business';
    document.getElementById('agent-card').hidden = track !== 'agent';
    var runBtn = document.getElementById('run');
    if (runBtn) {{
      runBtn.textContent = track === 'agent' ? '거래처 리포트 만들기'
        : (track === 'business' ? '우리 회사 지원사업 찾기' : '지원금 찾기');
    }}
    var extra = document.getElementById('more-extra');
    if (extra) {{
      extra.textContent = track === 'business' ? '업력·업종·규모' : '나이·소득·상황';
    }}
    if (track === 'agent') {{
      var more = document.getElementById('more-conditions');
      if (more) {{ more.open = false; }}
    }}
  }}
  Array.prototype.slice.call(document.querySelectorAll('input[name=track]'))
    .forEach(function(input){{ input.addEventListener('change', applyTrack); }});
  applyTrack();

  function selectedSituations(){{
    return Array.prototype.slice.call(document.querySelectorAll('input[name=situation]:checked'))
      .map(function(input){{ return input.value; }});
  }}

  function buildProfile(){{
    var profile = {{}};
    var track = currentTrack();
    profile.track = track;
    if (document.getElementById('birth_year').value) {{
      profile.birth_year = parseInt(document.getElementById('birth_year').value, 10);
    }}
    var sex = document.querySelector('input[name=sex]:checked');
    if (sex) {{ profile.sex = sex.value; }}
    if (sido.value || sigungu.value) {{
      profile.region = {{ sido: sido.value, sigungu: sigungu.value }};
    }}
    if (track === 'business') {{
      var business = {{}};
      if (document.getElementById('biz_status').value) {{
        business.status = document.getElementById('biz_status').value;
      }}
      if (document.getElementById('biz_entity').value) {{
        business.entity = document.getElementById('biz_entity').value;
      }}
      if (document.getElementById('biz_years').value) {{
        business.years = parseFloat(document.getElementById('biz_years').value);
      }}
      if (document.getElementById('biz_industry').value) {{
        business.industry = document.getElementById('biz_industry').value;
      }}
      profile.business = business;
    }} else {{
      if (document.getElementById('household_size').value) {{
        profile.household_size = parseInt(document.getElementById('household_size').value, 10);
      }}
      if (document.getElementById('income_band').value) {{
        profile.income_band = document.getElementById('income_band').value;
      }}
      profile.situations = selectedSituations();
      var years = document.getElementById('children_years').value
        .split(/[,\\s]+/).filter(Boolean).map(function(value){{ return parseInt(value, 10); }})
        .filter(function(value){{ return value > 1900; }});
      if (years.length) {{ profile.children_years = years; }}
    }}
    return profile;
  }}

  function el(tag, className, text){{
    var node = document.createElement(tag);
    if (className) {{ node.className = className; }}
    if (text !== undefined) {{ node.textContent = text; }}
    return node;
  }}

  // 결과 화면 상태
  var PAGE_SIZE = 10;
  var activeFilter = 'none';
  var lastData = null;       // 지금 그린 응답(판정 하나만 받은 것일 수 있다)
  var fullData = null;       // 판정 필터가 없는 전체 응답
  var lastPayload = null;    // 같은 조건으로 다시 조회할 때 쓰는 요청 본문
  var serverVerdict = null;  // 서버에서 판정 하나만 골라 받아 왔는지
  var fetching = false;
  var shown = PAGE_SIZE;
  var VERDICT_LABELS = {{
    eligible_likely: '받을 가능성 높음',
    check_needed: '조건 확인 필요',
    insufficient_info: '정보 부족'
  }};
  var VERDICT_RANK = {{eligible_likely: 0, check_needed: 1, insufficient_info: 2}};
  // 분야 표시 순서 — 같은 판정·비슷한 마감 안에서 주거→보육→고용 순으로 읽히게.
  var fieldOrder = ['주거·주택', '보육·교육', '고용·창업·경제', '생활·복지', '보건·의료', '문화·여가', '농림·어업', '행정·기타'];
  var fieldRank = {{}};
  fieldOrder.forEach(function(name, index){{ fieldRank[name] = index; }});

  function fieldBucket(row){{
    var fl = String(row.field_label || row.field || '기타').trim();
    if (/주거|주택|전세|월세/.test(fl)) return '주거·주택';
    if (/보육|교육|아동|양육/.test(fl)) return '보육·교육';
    if (/고용|창업|사업화|정책자금|R&D|멘토링/.test(fl)) return '고용·창업·경제';
    if (/보건|의료|건강/.test(fl)) return '보건·의료';
    if (/문화|체육|관광|행사/.test(fl)) return '문화·여가';
    if (/농림|어업/.test(fl)) return '농림·어업';
    if (/생활|복지/.test(fl)) return '생활·복지';
    return '행정·기타';
  }}

  // 요약·칩 숫자는 반환 목록(상한에 잘림)이 아니라 서버 집계를 쓴다.
  function verdictTotal(result, kind, code){{
    var kv = result.kind_verdict_counts;
    if (!kv) return null;
    if (!kind || kind === 'none') {{
      var grant = (kv.grant && kv.grant[code]) || 0;
      var program = (kv.program && kv.program[code]) || 0;
      return grant + program;
    }}
    return (kv[kind] && kv[kind][code]) || 0;
  }}

  function countOf(result, code){{
    var count = verdictTotal(result, 'none', code);
    if (count !== null) return count;
    count = 0;
    (result.results || []).forEach(function(row){{
      if (row.verdict && row.verdict.code === code) count += 1;
    }});
    return count;
  }}

  function baseResult(){{
    if (fullData && fullData.result) return fullData.result;
    return (lastData && lastData.result) || {{}};
  }}

  function refetchVerdict(code){{
    if (!lastPayload || fetching) return;
    fetching = true;
    var statusEl = document.getElementById('status');
    if (statusEl) statusEl.textContent = '판정별로 다시 조회하는 중…';
    var body = JSON.parse(JSON.stringify(lastPayload));
    body.verdict = code;
    body.limit = 200;
    body.balance_verdicts = false;
    fetch('/v1/tools/search_subsidies', {{
      method: 'POST',
      headers: {{'Content-Type': 'application/json'}},
      body: JSON.stringify(body)
    }}).then(function(response){{
      if (!response.ok) throw new Error('HTTP ' + response.status);
      return response.json();
    }}).then(function(data){{
      if (!data.ok) throw new Error(data.message || data.error || 'error');
      serverVerdict = code;
      if (statusEl) statusEl.textContent = '';
      renderResults(data);
    }}).catch(function(error){{
      if (statusEl) statusEl.textContent = '판정별 다시 조회에 실패했습니다(' + error.message + '). 잠시 뒤 다시 시도해 주세요.';
    }}).finally(function(){{ fetching = false; }});
  }}

  function goFullView(){{
    activeFilter = 'none';
    if (serverVerdict) {{
      serverVerdict = null;
      renderResults(fullData || lastData);
    }} else {{
      renderResults(lastData);
    }}
  }}

  function applyVerdict(code){{
    var total = countOf(baseResult(), code);
    var have = 0;
    (((lastData || {{}}).result || {{}}).results || []).forEach(function(row){{
      if (row.verdict && row.verdict.code === code) have += 1;
    }});
    if (serverVerdict === code) {{ activeFilter = code; renderResults(lastData); return; }}
    if (lastPayload && (serverVerdict || have < total)) {{
      activeFilter = code;
      refetchVerdict(code);
      return;
    }}
    activeFilter = code;
    renderResults(lastData);
  }}

  function deadlineDays(row){{
    var deadline = ((row.application || {{}}).deadline) || {{}};
    var left = deadline.days_left;
    return (typeof left === 'number') ? left : null;
  }}

  // 받을 가능성 → 마감 임박 → 분야 순. 조건에 맞는 것을 위에 둔다.
  function sortRows(rows){{
    return rows.slice().sort(function(a, b){{
      var ra = VERDICT_RANK[(a.verdict || {{}}).code];
      var rb = VERDICT_RANK[(b.verdict || {{}}).code];
      if (ra === undefined) ra = 9;
      if (rb === undefined) rb = 9;
      if (ra !== rb) return ra - rb;
      var da = deadlineDays(a), db = deadlineDays(b);
      var na = (da === null) ? 1e9 : da;
      var nb = (db === null) ? 1e9 : db;
      if (na !== nb) return na - nb;
      var fa = fieldRank[fieldBucket(a)], fb = fieldRank[fieldBucket(b)];
      return (fa === undefined ? 9 : fa) - (fb === undefined ? 9 : fb);
    }});
  }}

  // 맨 위 요약 — "총 N건 찾았어요 / 신청 가능 M건".
  function renderSummary(){{
    var summary = document.getElementById('summary');
    var counts = document.getElementById('counts');
    summary.innerHTML = '';
    counts.innerHTML = '';

    var result = baseResult();
    var kindTotals = result.kind_counts;
    var total = result.matched_total;
    if (total === null || total === undefined) {{
      total = kindTotals ? ((kindTotals.grant || 0) + (kindTotals.program || 0))
        : ((result.results || []).length);
    }}
    var eligible = countOf(result, 'eligible_likely');
    var check = countOf(result, 'check_needed');
    var info = countOf(result, 'insufficient_info');

    var main = el('p', 'sum-main');
    main.appendChild(document.createTextNode('총 '));
    main.appendChild(el('b', null, String(total)));
    main.appendChild(document.createTextNode('건 찾았어요'));
    summary.appendChild(main);

    var sub = el('p', 'sum-sub');
    sub.appendChild(document.createTextNode('신청 가능 '));
    sub.appendChild(el('b', null, String(eligible)));
    sub.appendChild(document.createTextNode('건 · 조건 확인 필요 ' + check + '건 · 정보 부족 ' + info + '건'));
    summary.appendChild(sub);

    var activeCode = serverVerdict || (activeFilter === 'none' ? 'all' : activeFilter);
    [['all', '전체', total],
     ['eligible_likely', VERDICT_LABELS.eligible_likely, eligible],
     ['check_needed', VERDICT_LABELS.check_needed, check],
     ['insufficient_info', VERDICT_LABELS.insufficient_info, info]].forEach(function(opt){{
      if (opt[0] !== 'all' && !opt[2]) return;
      var button = el('button', activeCode === opt[0] ? 'active' : null,
        opt[1] + ' ' + opt[2] + '건');
      button.type = 'button';
      button.addEventListener('click', function(){{
        if (opt[0] === 'all' || activeCode === opt[0]) {{ goFullView(); return; }}
        applyVerdict(opt[0]);
      }});
      counts.appendChild(button);
    }});

    if (serverVerdict) {{
      var back = el('button', null, '전체 결과로 돌아가기');
      back.type = 'button';
      back.style.marginLeft = '2px';
      back.addEventListener('click', goFullView);
      counts.appendChild(back);
    }}
  }}

  function buildCard(row){{
    var wrap = el('article', 'result');
    var top = el('div', 'result-top');
    top.appendChild(el('h3', null, row.name || '이름 미기재'));
    var verdict = row.verdict || {{}};
    top.appendChild(el('span', 'badge ' + (verdict.code || ''), verdict.label_ko || ''));
    wrap.appendChild(top);

    if (row.amount) {{
      wrap.appendChild(el('p', 'amount', String(row.amount)));
    }}

    var app = row.application || {{}};
    var deadline = app.deadline || {{}};
    var left = deadline.days_left;
    var meta = el('p', 'meta');
    if (typeof left === 'number' && left >= 0 && left <= 7) {{
      meta.appendChild(el('b', null, 'D-' + left + ' 마감임박'));
      meta.appendChild(document.createTextNode(' · '));
    }}
    var when = deadline.end_date ? ('마감 ' + deadline.end_date)
      : (deadline.label_ko || app.deadline_text || '마감일 미기재');
    meta.appendChild(document.createTextNode(when));
    if (row.agency) {{
      meta.appendChild(document.createTextNode(' · ' + row.agency));
    }}
    wrap.appendChild(meta);

    var cta = el('div', 'cta');
    if (row.online_url) {{
      var apply = el('a', null, '신청하러 가기');
      apply.href = row.online_url;
      apply.target = '_blank';
      apply.rel = 'noopener noreferrer';
      cta.appendChild(apply);
    }}
    if (row.detail_url) {{
      var detail = el('a', 'ghost', '공고 자세히');
      detail.href = row.detail_url;
      detail.target = '_blank';
      detail.rel = 'noopener noreferrer';
      cta.appendChild(detail);
    }}
    if (cta.childNodes.length) {{ wrap.appendChild(cta); }}

    var details = el('details', 'more');
    details.appendChild(el('summary', null, '자세히 보기'));
    if (row.business_summary_ko) {{
      details.appendChild(el('p', null, '신청자격: ' + row.business_summary_ko));
    }}
    if (row.amount) {{
      details.appendChild(el('p', null, '지원 내용: ' + row.amount));
    }}
    var why = el('div', 'why');
    why.appendChild(el('strong', null, '판정 근거'));
    var list = el('ul');
    (row.why || []).forEach(function(rule){{
      if (rule.state === 'pass' || rule.state === 'fail' || rule.state === 'unknown') {{
        list.appendChild(el('li', null, rule.reason_ko));
      }}
    }});
    why.appendChild(list);
    details.appendChild(why);

    var missing = row.missing_information || [];
    if (missing.length) {{
      var ask = el('div', 'ask');
      ask.appendChild(el('strong', null, '이걸 알려 주시면 더 정확해져요'));
      var ul = el('ul');
      missing.forEach(function(item){{ ul.appendChild(el('li', null, item.question_ko)); }});
      ask.appendChild(ul);
      details.appendChild(ask);
    }}

    ['신청기한: ' + (app.deadline_text || deadline.label_ko || '미기재'),
     '신청방법: ' + (app.how || '미기재'),
     '문의처: ' + (row.contact || '미기재'),
     '데이터 기준일: ' + (row.source_updated_at || '미기재')].forEach(function(line){{
      details.appendChild(el('p', null, line));
    }});
    if (row.criteria_excerpt) {{
      details.appendChild(el('p', null, '선정기준(원문): ' + row.criteria_excerpt
        + (row.criteria_state === 'missing' ? ' — 원본에 선정기준이 비어 있습니다.' : '')));
    }}
    if (row.criteria_flags && row.criteria_flags.length) {{
      details.appendChild(el('p', null, '원문에 함께 있는 요건: ' + row.criteria_flags.join(', ')));
    }}
    if (row.attribution_ko) {{
      details.appendChild(el('p', 'origin', row.attribution_ko));
    }}
    wrap.appendChild(details);
    return wrap;
  }}

  // 아무 조건 없이 찾았는지 — 그때는 화면이 '전부'를 보여 주므로 한 줄 안내를 붙인다.
  function noCondition(){{
    var kw = document.getElementById('keyword');
    return !sido.value && !sigungu.value && !(kw && kw.value.trim())
      && !document.getElementById('birth_year').value && !selectedSituations().length;
  }}

  function renderResults(data, keepPage){{
    lastData = data;
    if (!serverVerdict && !(data.result && data.result.verdict_filter)) {{ fullData = data; }}
    if (window.GRNT_SHARE && window.GRNT_SHARE.update) {{
      window.GRNT_SHARE.update(data);
    }}
    var result = data.result || {{}};
    var card = document.getElementById('results-card');
    var box = document.getElementById('results');
    if (!keepPage) {{ shown = PAGE_SIZE; }}
    box.innerHTML = '';
    card.hidden = false;

    renderSummary();

    var allRows = result.results || [];
    var rows = sortRows(activeFilter === 'none' ? allRows : allRows.filter(function(row){{
      return row.verdict && row.verdict.code === activeFilter;
    }}));

    var trackNote = result.track === 'business' ? '창업·기업'
      : (result.track === 'agent' ? '거래처 리포트' : '개인·가구');
    var subText = trackNote + ' 조건으로 제도 ' + (result.scanned || 0) + '건을 살펴봤어요';
    if (result.closed_hidden) {{
      subText += ' (지난 공고 ' + result.closed_hidden + '건 제외)';
    }}
    if (result.verdict_filter) {{
      subText += ' · ' + (VERDICT_LABELS[result.verdict_filter] || result.verdict_filter)
        + ' ' + (result.matched_total || 0) + '건';
      if (result.truncated) {{
        subText += ' 중 상위 ' + (result.returned || 0) + '건';
      }}
    }} else if (result.truncated && result.matched_total) {{
      subText += ' · 조건에 맞는 ' + result.matched_total + '건 중 상위 ' + (result.returned || 0) + '건';
    }}
    subText += '. 판정은 확정이 아니라 사전 점검이에요.';
    if (noCondition()) {{
      subText += ' 지역이나 검색어를 넣으면 후보가 훨씬 줄어들어요.';
    }}
    document.getElementById('results-sub').textContent = subText;

    if (result.keyword_note_ko) {{
      var kwNotice = el('div', 'notice');
      kwNotice.style.margin = '0 0 12px';
      kwNotice.textContent = result.keyword_note_ko;
      box.appendChild(kwNotice);
    }}

    var portalStatus = result.local_portal_status || null;
    if (portalStatus && portalStatus.supported === false && portalStatus.notice_ko) {{
      var portalNotice = el('div', 'notice');
      portalNotice.style.margin = '0 0 14px';
      portalNotice.textContent = '구·군청 자체 공지 안내: ' + portalStatus.notice_ko;
      box.appendChild(portalNotice);
    }}

    if (!rows.length) {{
      box.appendChild(el('div', 'empty',
        activeFilter === 'none'
          ? '조건에 맞는 지원금을 찾지 못했어요. 지역을 바꾸거나 검색어를 지우고 다시 찾아보세요.'
          : '이 판정에 해당하는 항목이 없어요. 위의 전체를 눌러 다시 보세요.'));
    }}
    rows.slice(0, shown).forEach(function(row){{ box.appendChild(buildCard(row)); }});

    var moreBtn = document.getElementById('more-results');
    if (rows.length > shown) {{
      moreBtn.hidden = false;
      moreBtn.textContent = '더 보기 (' + (rows.length - shown) + '건)';
    }} else {{
      moreBtn.hidden = true;
    }}

    var notes = (result.profile && result.profile.missing_core) || [];
    document.getElementById('results-foot').textContent = notes.length
      ? '더 알려 주시면 판정이 정확해져요: ' + notes.map(function(item){{return item.question_ko;}}).join(' ')
      : (result.disclaimer_ko || '');
  }}

  var lastReportPayload = null;

  function numberOrNull(id){{
    var raw = document.getElementById(id).value;
    if (raw === '' || raw === null) return null;
    var value = parseFloat(raw);
    return isNaN(value) ? null : value;
  }}

  function reportPayload(){{
    var payload = {{limit: 60}};
    if (sido.value) payload.sido = sido.value;
    if (sigungu.value) payload.sigungu = sigungu.value;
    var industry = document.getElementById('agent_industry').value;
    if (industry) payload.industry = industry;
    var employees = numberOrNull('agent_employees');
    if (employees !== null) payload.employees = employees;
    var revenue = numberOrNull('agent_revenue_eok');
    if (revenue !== null) payload.annual_revenue_eok = revenue;
    var years = numberOrNull('agent_years');
    if (years !== null) payload.biz_years = years;
    var entity = document.getElementById('agent_entity').value;
    if (entity) payload.biz_entity = entity;
    var statusValue = document.getElementById('agent_status').value;
    if (statusValue) payload.biz_status = statusValue;
    var interest = Array.prototype.slice
      .call(document.querySelectorAll('input[name=interest]:checked'))
      .map(function(input){{ return input.value; }});
    if (interest.length) payload.interest = interest;
    var kw = document.getElementById('keyword');
    if (kw && kw.value.trim()) payload.keyword = kw.value.trim();
    var closed = document.getElementById('include_closed');
    if (closed && closed.checked) payload.include_closed = true;
    return payload;
  }}

  function queryString(payload){{
    var params = [];
    Object.keys(payload || {{}}).forEach(function(key){{
      var value = payload[key];
      if (value === null || value === undefined || value === '') return;
      var list = Array.isArray(value) ? value : [value];
      list.forEach(function(item){{
        params.push(encodeURIComponent(key) + '=' + encodeURIComponent(String(item)));
      }});
    }});
    return params.join('&');
  }}

  function reportTable(rows){{
    var table = el('table', 'report-table');
    var head = el('thead');
    var headRow = el('tr');
    ['공고명', '소관기관', '지원유형', '마감일', 'D-day', '판정', '신청'].forEach(function(label){{
      headRow.appendChild(el('th', null, label));
    }});
    head.appendChild(headRow);
    table.appendChild(head);
    var body = el('tbody');
    rows.forEach(function(row){{
      var tr = el('tr');
      tr.appendChild(el('td', null, row.name || ''));
      tr.appendChild(el('td', null, row.agency || ''));
      tr.appendChild(el('td', null, row.support_type || ''));
      tr.appendChild(el('td', 'nowrap', row.deadline_date || row.deadline_text || '미기재'));
      tr.appendChild(el('td', 'nowrap' + (row.closing_soon ? ' soon' : ''), row.d_day || ''));
      tr.appendChild(el('td', 'nowrap', (row.verdict && row.verdict.label_ko) || ''));
      var linkCell = el('td', 'nowrap');
      if (row.link) {{
        var anchor = el('a', null, '신청');
        anchor.href = row.link;
        anchor.target = '_blank';
        anchor.rel = 'noopener noreferrer';
        linkCell.appendChild(anchor);
      }} else {{
        linkCell.textContent = '—';
      }}
      tr.appendChild(linkCell);
      body.appendChild(tr);
    }});
    table.appendChild(body);
    return table;
  }}

  function renderReport(data){{
    var result = data.result || {{}};
    var client = result.client || {{}};
    var summary = result.summary || {{}};
    var card = document.getElementById('report-card');
    var box = document.getElementById('report-body');
    var actions = document.getElementById('report-actions');
    var sum = document.getElementById('report-sum');
    box.innerHTML = ''; actions.innerHTML = ''; sum.innerHTML = '';
    document.getElementById('results-card').hidden = true;
    card.hidden = false;

    var employees = (client.employees === null || client.employees === undefined)
      ? '미입력' : client.employees + '명';
    var years = (client.biz_years === null || client.biz_years === undefined)
      ? '미입력' : String(Number(client.biz_years)) + '년';
    document.getElementById('report-sub').textContent =
      (client.industry_label || '업종 미지정') + ' · 상시근로자 ' + employees +
      ' · 연매출 ' + (client.annual_revenue_label || '미입력') +
      ' · 업력 ' + years + ' · ' + (client.region_label || '전국') +
      ' · ' + (result.scanned || 0) + '건을 대조했습니다.';

    var query = queryString(lastReportPayload);
    var csvLink = el('a', null, 'CSV 다운로드');
    csvLink.href = '/v1/report/export.csv?' + query;
    csvLink.setAttribute('download', '');
    actions.appendChild(csvLink);
    var printLink = el('a', null, '인쇄용 요약 뷰');
    printLink.href = '/v1/report/print.html?' + query;
    printLink.target = '_blank';
    printLink.rel = 'noopener noreferrer';
    actions.appendChild(printLink);

    [['후보', summary.total || 0], ['우선 검토', summary.high_priority || 0],
     ['마감임박 D-7', summary.d7_count || 0]].forEach(function(pair){{
      sum.appendChild(el('span', null, pair[0] + ' ' + pair[1] + '건'));
    }});
    (result.sections || []).forEach(function(section){{
      sum.appendChild(el('span', null, section.category_label + ' ' + section.count + '건'));
    }});

    var sizeBox = document.getElementById('report-size');
    var size = result.size_estimate || {{}};
    sizeBox.innerHTML = '';
    if (size.summary_ko) {{
      sizeBox.hidden = false;
      sizeBox.appendChild(el('strong', null, '규모 판단 — ' + size.summary_ko));
      var noteList = el('ul');
      (size.notes_ko || []).forEach(function(note){{
        noteList.appendChild(el('li', null, note));
      }});
      if (noteList.childNodes.length) sizeBox.appendChild(noteList);
    }} else {{
      sizeBox.hidden = true;
    }}

    if ((result.d7 || []).length) {{
      var d7Sec = el('div', 'report-sec');
      var d7Head = el('h3', null, '마감 임박(D-7)');
      d7Head.appendChild(el('small', null, '이번 주에 신청을 끝내야 하는 공고'));
      d7Sec.appendChild(d7Head);
      var d7Wrap = el('div', 'table-wrap');
      d7Wrap.appendChild(reportTable(result.d7));
      d7Sec.appendChild(d7Wrap);
      box.appendChild(d7Sec);
    }}

    (result.sections || []).forEach(function(section){{
      var sec = el('div', 'report-sec');
      var title = el('h3', null, section.category_label || '');
      title.appendChild(el('small', null,
        (section.duty_ko || '') + ' · ' + (section.count || 0) + '건'));
      sec.appendChild(title);
      var tableWrap = el('div', 'table-wrap');
      tableWrap.appendChild(reportTable(section.rows || []));
      sec.appendChild(tableWrap);
      box.appendChild(sec);
    }});

    if (!(result.sections || []).length) {{
      box.appendChild(el('div', 'empty',
        '조건에 맞는 공고가 나오지 않았습니다. 업종·규모·지역을 바꿔 다시 시도해 보세요.'));
    }}

    var footText = result.disclaimer_ko || '';
    if ((result.notes_ko || []).length) {{
      footText += ' ' + result.notes_ko.join(' ');
    }}
    document.getElementById('report-foot').textContent = footText;
  }}

  function runReport(){{
    var button = document.getElementById('run');
    button.disabled = true;
    status.textContent = '거래처 리포트를 만드는 중…';
    lastReportPayload = reportPayload();
    fetch('/v1/tools/business_report', {{
      method: 'POST',
      headers: {{'Content-Type': 'application/json'}},
      body: JSON.stringify(lastReportPayload)
    }}).then(function(response){{
      if (!response.ok) {{ throw new Error('HTTP ' + response.status); }}
      return response.json();
    }}).then(function(data){{
      if (!data.ok) {{ throw new Error(data.message || data.error || 'error'); }}
      status.textContent = '';
      renderReport(data);
      document.getElementById('report-card').scrollIntoView({{behavior:'smooth', block:'start'}});
    }}).catch(function(error){{
      status.textContent = '리포트를 만들지 못했습니다(' + error.message + '). 잠시 뒤 다시 시도해 주세요.';
    }}).finally(function(){{
      button.disabled = false;
    }});
  }}

  var form = document.getElementById('check');
  var status = document.getElementById('status');

  function setTrack(value){{
    var radio = document.querySelector('input[name=track][value="' + value + '"]');
    if (radio && !radio.checked) {{
      radio.checked = true;
      radio.dispatchEvent(new Event('change', {{bubbles: true}}));
    }}
  }}

  function search(){{
    var button = document.getElementById('run');
    button.disabled = true;
    status.textContent = '찾는 중…';
    var includeClosedEl = document.getElementById('include_closed');
    var kwEl = document.getElementById('keyword');
    var payload = {{
      profile: buildProfile(),
      limit: 200,
      balance_kinds: true,
      balance_verdicts: true,
      include_closed: !!(includeClosedEl && includeClosedEl.checked)
    }};
    if (kwEl && kwEl.value.trim()) {{
      payload.keyword = kwEl.value.trim();
    }}
    activeFilter = 'none';
    serverVerdict = null;
    fullData = null;
    lastPayload = payload;
    fetch('/v1/tools/search_subsidies', {{
      method: 'POST',
      headers: {{'Content-Type': 'application/json'}},
      body: JSON.stringify(payload)
    }}).then(function(response){{
      if (!response.ok) {{ throw new Error('HTTP ' + response.status); }}
      return response.json();
    }}).then(function(data){{
      if (!data.ok) {{ throw new Error(data.message || data.error || 'error'); }}
      status.textContent = '';
      fullData = data;
      renderResults(data);
      document.getElementById('results-card').scrollIntoView({{behavior:'smooth', block:'start'}});
    }}).catch(function(error){{
      status.textContent = '찾지 못했습니다(' + error.message + '). 잠시 뒤 다시 시도해 주세요.';
    }}).finally(function(){{
      button.disabled = false;
    }});
  }}

  form.addEventListener('submit', function(event){{
    event.preventDefault();
    if (currentTrack() === 'agent') {{
      runReport();
      return;
    }}
    search();
  }});

  var agentRun = document.getElementById('agent-run');
  if (agentRun) {{
    agentRun.addEventListener('click', function(){{
      form.dispatchEvent(new Event('submit', {{cancelable: true}}));
    }});
  }}

  // 대표 예시 — 누르면 조건을 채우고 바로 찾는다.
  Array.prototype.slice.call(document.querySelectorAll('.examples button')).forEach(function(btn){{
    btn.addEventListener('click', function(){{
      var kwInput = document.getElementById('keyword');
      if (kwInput) {{ kwInput.value = btn.getAttribute('data-kw') || ''; }}
      var target = btn.getAttribute('data-track');
      if (target) {{ setTrack(target); }}
      search();
    }});
  }});

  var moreResults = document.getElementById('more-results');
  if (moreResults) {{
    moreResults.addEventListener('click', function(){{
      shown += PAGE_SIZE;
      renderResults(lastData, true);
    }});
  }}
}})();
</script>
<script>{share_script}</script>
<script>{extra_script}</script>
</body>
</html>
"""




def render_not_found(path: str = "/", *, reason: str = "") -> str:
    """사람용 404 페이지 — 잘못된 주소로 온 사람을 홈·목록으로 돌려보낸다.

    `/v1/` 경로는 기계용이라 서버가 JSON 404 를 그대로 돌려준다(server.py).
    """
    from html import escape

    requested = escape(str(path or "/")[:120])
    reason_line = (
        f'<p class="meta">분류: {escape(reason)}</p>' if reason else ""
    )
    return f"""<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light dark">
<title>페이지를 찾을 수 없습니다 (404) | GRNT</title>
<meta name="description" content="요청한 주소의 페이지가 없습니다. GRNT 홈에서 조건으로 지원금을 판정하거나 주제·지역 목록으로 이동하세요.">
<meta name="robots" content="noindex,follow">
<meta property="og:title" content="페이지를 찾을 수 없습니다 (404) | GRNT">
<style>{BASE_CSS}</style>
</head>
<body>
<div class="wrap">
<header class="top">
  <div class="brand">
    <div class="mark" aria-hidden="true">G</div>
    <div><h1>GRNT · 개인·창업 지원금 판정기</h1>
    <p class="en">KOREA GRANT &amp; SUBSIDY INTELLIGENCE</p></div>
  </div>
</header>
<main>
  <section class="card" style="margin-top:16px">
    <h2>찾으시는 페이지가 없습니다 (404)</h2>
    <p class="sub">주소가 바뀌었거나 오타일 수 있습니다. 아래에서 바로 이동하세요.</p>
    <p class="meta">요청 경로: <code>{requested}</code></p>
    {reason_line}
    <div class="links">
      <a class="pill" href="/">내 조건으로 지원금 찾기</a>
      <a class="pill ghost" href="/s/">주제별 지원금</a>
      <a class="pill ghost" href="/regions/">시·도별 지원금</a>
      <a class="pill ghost" href="/guides/">자주 묻는 질문</a>
    </div>
  </section>
</main>
<p class="foot">공개 데이터 기반 사전 점검입니다. 최종 수급·선정 여부는 소관기관 심사로 결정됩니다.</p>
</div>
</body>
</html>
"""


def region_payload() -> Dict[str, Any]:
    return {sido: [name for _code, name in rows]
            for sido, rows in regions.SIGUNGU_BY_SIDO.items()}
