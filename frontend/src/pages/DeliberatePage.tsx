// 심의 전용 페이지 — 화두를 던지면 전문가 다중 라운드 심의(불량 화두면 SignalForge 환기 선행), 이력은 챗과 분리
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { useChat } from '../state/ChatContext';
import { ActivityPanel } from '../components/chat/ActivityPanel';
import { ChatSidebar } from '../components/chat/ChatSidebar';
import { Composer, type ComposerHandle } from '../components/chat/Composer';
import { DelibOptsPanel } from '../components/chat/DelibOptsPanel';
import { ExpertPicker, type DelibExtra, type Persona } from '../components/chat/ExpertPicker';
import { ExportBar } from '../components/chat/ExportBar';
import { MessageList } from '../components/chat/MessageList';
import { SubjectPicker } from '../components/chat/SubjectPicker';
import { EMPTY_SUBJECT, candidatesFromConversation, subjectWire, type SubjectDraft } from '../components/chat/subject';
import { IconFile, IconPanel, IconPencil, IconPlus, IconSpark } from '../components/chat/icons';
import { fetchDeliberateExperts, type ExpertsResponse } from '../api/chat.api';
import type { TeamSnapshot } from '../api/teams.api';
import { JOB_BY_ID, JOB_GROUPS, JOB_ROUTING, jobsByGroup, type JobId } from '../components/chat/delibTaxonomy';
import { loadSidebarOpen, saveSidebarOpen } from '../state/chatStore';
import '../styles/chat.css';
import '../styles/chatpage.css';

// 화두 예시 — 불량 계열(SignalForge 환기 경로)과 일반 설계 화두를 섞어 노출.
const EXAMPLE_TOPICS = [
  '배터리 스웰링 불량이 보고되고 있어 — 셀 적층 설계에서 어떤 대응이 우선인가',
  'FPCB 적층 동박을 두껍게 vs 얇게 — 강성·폴딩·낙하 관점 종합',
  '폴더블 힌지 구간 크랙 불량 — 재료 교체 vs 구조 보강 어느 쪽이 맞나',
  '리플로우 warpage 산포를 줄이려면 대칭 적층과 동박 밸런스 중 무엇이 먼저인가',
];

const FLOW_HINT =
  '화두에 불량·품질 얘기가 있으면 SignalForge 최근 이슈를 먼저 환기하고, 관련 전문가들이 여러 라운드로 심의해 Report Archive 보고서까지 남깁니다';

// 라우팅은 delibTaxonomy JOB_ROUTING 을 공유한다(브리프·랜딩 통일, 하드코딩 제거).

const SIM_SUGGESTIONS = [
  '적색 발광이 외곽부터 액자 모양으로 죽어 들어가는데 UV 를 쬐면 회복되고 다시 재발한다',
  '리플로우 후 warpage 산포가 커지는 원인을 계산으로 좁히고 싶다',
  '낙하 시 특정 모서리에서만 크랙이 나는데 어떤 해석으로 재현할 수 있나',
];

// 시험계획 예시 — '무엇을 먼저 측정할 것인가' 형태로. 물성 확보·수명·공정 산포 세 갈래.
const TEST_SUGGESTIONS = [
  '낙하·충격 해석용 물성 확보 — 무엇을 먼저 측정할 것인가',
  '접착·테이프 계면의 신뢰성 판정을 위해 어떤 시험을 설계해야 하나',
  '리플로우 warpage 산포의 지배 인자를 가리는 DOE 를 짜고 싶다',
];

// 판단 그룹(원인규명·안선택·신뢰판정) 예시 — 진단·선택·판정 세 갈래.
const JUDGE_SUGGESTIONS = [
  '특정 로트에서만 폴더블 힌지 크랙이 나는데 원인을 못 좁히고 있다',
  '방열 설계안 A(그래파이트) vs B(베이퍼챔버) — 무게·성능·원가로 못 정하겠다',
  '이 낙하 해석 결과로 양산 go 를 내도 되는지 판정이 필요하다',
];

// 입력 예시는 선택한 Job 의 성격에 맞춘다 — sim/test 전용, 판단 그룹 공용, 그 외 일반 화두.
const SUGGESTIONS_BY_JOB = (job: JobId): readonly string[] =>
  job === 'sim-plan'
    ? SIM_SUGGESTIONS
    : job === 'test-plan'
      ? TEST_SUGGESTIONS
      : JOB_BY_ID[job].group === 'judge'
        ? JUDGE_SUGGESTIONS
        : EXAMPLE_TOPICS;

const isNarrow = () => window.matchMedia('(max-width: 900px)').matches;

// RA 저장 — '/보고서' 트리거로 에이전트 서버가 대화 이력을 코드로 blocks 화해 결정적으로 저장
// (LLM 재량에 맡기면 도구 인자를 텍스트로 에코하는 불안정성이 있어 서버 핸들러로 처리).
const RA_SAVE_PROMPT = '/보고서';
// 정리본 — LLM 이 읽고 결론·근거·미결로 재구성해 저장한다. 원문 보존형과 성격이 달라
// 버튼을 따로 둔다(하나로 합치면 어느 쪽이 저장됐는지 사람이 알 수 없다).
const RA_TIDY_PROMPT = '/보고서 정리';

/** 절차 실행 상세의 '심의로 넘기기' 가 넘긴 것(docs/procedures W-114) — 실행 id 와 보이기용 수뿐이다. 단계 기록은 심의를 여는 요청에
 *  실행 id(delib_opts.procedure_run)만 실으면 포털이 그 사람의 실행 원장에서 근거로 싣는다. */
type ProcedureRunRef = {
  run_id: string; title: string; count: number; dropped: number; failed: number; unknown: number; not_called: number;
  /** 절차의 전문가 팀 사본(docs/expert-teams 2-3) — 좌석으로 미리 채운다. null 이면 못 풀었다(team_why) — 추천으로 채운다 */
  team?: TeamSnapshot | null; team_why?: string;
};

/** 팀 사본 → 미리 채울 좌석(주 + 보조). 사람이 좌석 화면에서 고친다. 모양이 아니면 없음. */
function teamSeats(t: TeamSnapshot | null | undefined): Persona[] | undefined {
  if (!t || typeof t.lead?.key !== 'string') return undefined;
  return [t.lead, ...(Array.isArray(t.helpers) ? t.helpers : [])]
    .filter((m) => m && typeof m.key === 'string' && m.key)
    .map((m) => ({ key: m.key, name: m.name || m.key, role: '' }));
}

function procedureRunOf(state: unknown): ProcedureRunRef | null {
  const r = (state as { procedureRun?: Partial<ProcedureRunRef> } | null)?.procedureRun;
  return r && typeof r.run_id === 'string' && /^[0-9a-f]{32}$/.test(r.run_id) ? { title: '', count: 0, dropped: 0, failed: 0, unknown: 0,
                                                                              not_called: 0, ...r, run_id: r.run_id } : null;
}

function ProcedureRunChip({ run, onDrop }: { run: ProcedureRunRef; onDrop: () => void }) {
  const marks = [
    run.failed ? `실패 ${run.failed}` : '', run.unknown ? `실행 여부 모름 ${run.unknown}` : '',
    run.dropped ? `상한을 넘겨 뺀 단계 ${run.dropped}` : '', run.not_called ? `부르지 않은 단계 ${run.not_called}(근거 아님)` : '',
  ].filter(Boolean);
  return (
    <p className="cx-hero-hint" data-testid="procedure-run-chip">
      절차 실행 «{run.title}» 의 단계 기록 {run.count}건을 근거로 싣습니다{marks.length ? ` — ${marks.join(' · ')}` : ''}. 화두를 적고 심의
      유형을 고르세요.{' '}
      {run.team ? `좌석은 절차의 팀 「${run.team.name}」 으로 미리 채웁니다(고칠 수 있습니다). `
        : run.team === null ? `절차의 팀을 쓰지 못해 좌석은 추천으로 채웁니다 — ${run.team_why || '까닭 모름'}. ` : ''}
      <button type="button" className="cx-chip" onClick={onDrop}>떼기</button>
    </p>
  );
}

/** 자동 파이프라인 실행 상세의 '심의로 넘기기' 가 넘긴 것(docs/auto-pipeline AP-32) — 실행 id 와 보이기용 수뿐이다. 결과 봉투 · 보고서는 심의를
 *  여는 요청에 실행 id(delib_opts.auto_run)만 실으면 포털이 자동 파이프라인 원장에서 근거로 싣는다. 심의는 누른 사람의 이름으로 열린다. */
type AutoRunRef = { run_id: string; title: string; count: number; dropped: number; fail: number; marginal: number };

function autoRunOf(state: unknown): AutoRunRef | null {
  const r = (state as { autoRun?: Partial<AutoRunRef> } | null)?.autoRun;
  return r && typeof r.run_id === 'string' && /^[0-9a-f]{32}$/.test(r.run_id)
    ? { title: '', count: 0, dropped: 0, fail: 0, marginal: 0, ...r, run_id: r.run_id } : null;
}

function AutoRunChip({ run, onDrop }: { run: AutoRunRef; onDrop: () => void }) {
  const marks = [run.fail ? `판정 실패 ${run.fail}` : '', run.marginal ? `판정 경계 ${run.marginal}` : '',
    run.dropped ? `상한을 넘겨 뺀 근거 ${run.dropped}` : ''].filter(Boolean);
  return (
    <p className="cx-hero-hint" data-testid="auto-run-chip">
      자동 파이프라인 실행 «{run.title}» 의 해석 결과 · 보고서 {run.count}건을 근거로 싣습니다{marks.length ? ` — ${marks.join(' · ')}` : ''}. 화두를
      적고 심의 유형을 고르세요(심의는 내 이름으로 열립니다).{' '}
      <button type="button" className="cx-chip" onClick={onDrop}>떼기</button>
    </p>
  );
}

export default function DeliberatePage() {
  const { messages, activeId, activeConversation, setInput, newConversation, sendMessage, streaming, delibOpts, openServerConversation } = useChat();
  const location = useLocation();
  const navigate = useNavigate();
  // 진행 카드가 연 심의 대화(docs/request-1125 WD-13) — 포털이 엔진 잡을 들인 대화를 목록에 넣고 연다(메시지는 열 때 서버에서 읽는다)
  useEffect(() => {
    const oc = (location.state as { openConversation?: { id?: unknown; title?: unknown } } | null)?.openConversation;
    if (!oc || typeof oc.id !== 'string' || !oc.id) return;
    openServerConversation(oc.id, typeof oc.title === 'string' ? oc.title : '심의');
    navigate('.', { replace: true, state: null });
  }, [location.state, openServerConversation, navigate]);
  // 넘겨받은 절차 실행 — 다음 심의 시작에 한 번 실리고 떼어진다. 새 심의로 연다(열려 있던 대화의 뒤 발화는 심의를 열지 않는다).
  const [procRun, setProcRun] = useState<ProcedureRunRef | null>(() => procedureRunOf(location.state));
  // 넘겨받은 자동 파이프라인 실행(AP-32) — 절차 실행과 같이 다음 심의 시작에 한 번 실리고 떼어진다
  const [autoRun, setAutoRun] = useState<AutoRunRef | null>(() => autoRunOf(location.state));
  useEffect(() => {
    if (!procedureRunOf(location.state) && !autoRunOf(location.state)) return;
    newConversation();
    // 주소의 상태를 비운다 — 새로고침 · 뒤로 가기가 같은 실행을 다시 붙이지 않게
    navigate('.', { replace: true, state: null });
    // 들어올 때 한 번만 본다
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  const composerRef = useRef<ComposerHandle>(null);
  const threadRef = useRef<HTMLDivElement>(null); // 내보내기(HTML)가 캡처할 렌더 루트
  // 데스크톱은 저장된 선호를 따르고, 좁은 화면은 오버레이라 기본 닫힘.
  const [sidebarOpen, setSidebarOpen] = useState(() => !isNarrow() && loadSidebarOpen());
  // 심의 전 전문가 선정 단계 — 화두 제출 시 추천/풀을 받아 확인 패널을 띄운다(기본 자동, 확인 후 시작).
  const [picking, setPicking] = useState<{ topic: string; experts: ExpertsResponse | null } | null>(null);
  const [job, setJob] = useState<JobId>('default');
  const [mods, setMods] = useState<Set<string>>(new Set());
  // 심의 주제(docs/project-insight-graph M1) — 후보는 그 사람의 도구 결과(이 대화 · 허브 과제 찾기)에서만. 고르지 않으면 주제 없이 돈다.
  const [subject, setSubject] = useState<SubjectDraft>(EMPTY_SUBJECT);
  const subjectCands = useMemo(() => candidatesFromConversation(activeConversation), [activeConversation]);
  const toggleMod = (id: string) =>
    setMods((s) => {
      const n = new Set(s);
      if (n.has(id)) n.delete(id);
      else n.add(id);
      return n;
    });

  // 화두 제출 → 전문가 미리보기 로드 후 선정 패널 표시. 실패해도 패널은 열려(자동/수동 선택 가능).
  const startPicking = useCallback((topic: string) => {
    setPicking({ topic, experts: null });
    setInput('');
    void fetchDeliberateExperts(topic).then((experts) =>
      setPicking((cur) => (cur && cur.topic === topic ? { ...cur, experts } : cur)),
    );
  }, [setInput]);

  // 선정 확정 → 고른 전문가(+선택 도구·앱)로 심의 시작. personas 는 발굴 생략, tools 는 심의가
  // 실제 호출해 정량 근거로 주입한다(미선택이면 자동 파이프라인만 — 종전과 동일).
  // apps 는 호출 대상이 아니라 라운드 중 전문가 자유 조회의 범위 제한이다.
  const confirmExperts = useCallback((personas: Persona[], tools: string[], apps: string[], extra?: DelibExtra) => {
    const topic = picking?.topic;
    setPicking(null);
    if (!topic) return;
    const route = JOB_ROUTING[job];
    const subjectOpt = subjectWire(subject);
    setSubject(EMPTY_SUBJECT);
    const fromRun = procRun;
    setProcRun(null);
    const fromAuto = autoRun;
    setAutoRun(null);
    sendMessage(route.trigger + topic, {
      // 절차 실행의 단계 기록 — 실행 id 만 싣는다. 근거는 포털이 원장에서 짓는다(리스크 심사 계열 유형이면 서버가 거절한다).
      ...(fromRun ? { procedure_run: fromRun.run_id } : {}),
      // 자동 파이프라인 실행의 결과 봉투 · 보고서 — 실행 id 만 싣는다(AP-32, 리스크 심사 계열이면 서버가 거절한다)
      ...(fromAuto ? { auto_run: fromAuto.run_id } : {}),
      personas: personas.map((p) => ({ key: p.key, role: p.role })),
      // 심의 주제 — 서버가 같은 풀이로 다시 확인한다(브라우저 값은 근거가 아니다). 고르지 않았으면 싣지 않는다.
      ...(subjectOpt ? { subject: subjectOpt } : {}),
      ...(route.chair ? { chair_template: route.chair } : {}),
      ...(route.opts ?? {}),
      ...(mods.size ? { modifiers: [...mods] } : {}),
      ...(tools.length > 0 ? { tools } : {}),
      ...(apps.length > 0 ? { apps } : {}),
      // 'VOC 먼저 보기' — 고른 VOC 는 원천 근거, 보강 문장은 매 라운드 구속 의견, 직접 봤으면 자동 환기 끔.
      ...(extra?.evidence?.length ? { evidence: extra.evidence } : {}),
      ...(extra?.human_note ? { human_note: extra.human_note } : {}),
      ...(extra?.voc ? { voc: extra.voc } : {}),
    });
  }, [picking, sendMessage, job, mods, subject, procRun, autoRun]);

  const cancelPicking = useCallback(() => {
    const topic = picking?.topic ?? '';
    setPicking(null);
    if (topic) {
      setInput(topic);
      composerRef.current?.focus();
    }
  }, [picking, setInput]);

  const toggleSidebar = useCallback(() => {
    setSidebarOpen((v) => {
      const next = !v;
      if (!isNarrow()) saveSidebarOpen(next);
      return next;
    });
  }, []);

  const onSidebarNavigate = useCallback(() => {
    if (isNarrow()) setSidebarOpen(false);
  }, []);

  const fillPrompt = (text: string) => {
    setInput(text);
    composerRef.current?.focus();
  };

  const empty = messages.length === 0;

  return (
    <div className="cx-root">
      <ChatSidebar open={sidebarOpen} onToggle={toggleSidebar} onNavigate={onSidebarNavigate} />
      <div
        className={`cx-backdrop${sidebarOpen ? ' show' : ''}`}
        onClick={() => setSidebarOpen(false)}
        aria-hidden="true"
      />

      <section className="cx-main" aria-label="심의">
        {!sidebarOpen && (
          <div className="cx-mainbar">
            <button
              type="button"
              className="cx-fab"
              onClick={toggleSidebar}
              aria-label="사이드바 열기"
              title="사이드바 열기"
            >
              <IconPanel width={16} height={16} />
            </button>
            <button
              type="button"
              className="cx-fab"
              onClick={newConversation}
              aria-label="새 심의"
              title="새 심의"
            >
              <IconPlus width={16} height={16} />
            </button>
          </div>
        )}

        {empty ? (
          <div className={`cx-hero${picking ? ' cx-hero--picking' : ''}`} key={activeId ?? 'new'}>
            {picking ? (
              <div className="cx-hero-inner">
                {procRun && <ProcedureRunChip run={procRun} onDrop={() => setProcRun(null)} />}
                {autoRun && <AutoRunChip run={autoRun} onDrop={() => setAutoRun(null)} />}
                <SubjectPicker candidates={subjectCands} value={subject} onChange={setSubject} />
                <ExpertPicker
                  // 되묻기로 화두가 바뀌면 다시 마운트 — 새 추천으로 좌석을 다시 시딩한다.
                  key={picking.topic}
                  job={job}
                  onAugment={startPicking}
                  topic={picking.topic}
                  loading={picking.experts === null}
                  experts={picking.experts}
                  onConfirm={confirmExperts}
                  onCancel={cancelPicking}
                  // '온톨로지 먼저 보기'(docs/ontology-first M4) — 주제 과제로 정본 허브의 한 걸음 이웃을 고른다. 기준일 심의는 오늘의 허브라 그리지
                  // 않는다(이 화면에는 리스크 심사 · 봉인 입구가 없다 — 서버가 리스크 심사 계열 의장을 한 번 더 거절한다).
                  onto={delibOpts.as_of ? undefined : { spTask: subject.spTask, chair: JOB_ROUTING[job].chair }}
                  // 절차의 전문가 팀(docs/expert-teams 2-3) — 넘겨받은 사본으로 좌석을 미리 채운다. 이 화면에는 리스크 심사 입구가 없다(ET-5)
                  seedSeats={teamSeats(procRun?.team)}
                  seedNote={procRun?.team ? `절차의 팀 「${procRun.team.name}」 으로 좌석을 미리 채웠습니다 — 빼거나 더해서 시작하세요.` +
                    (procRun.team_why ? ` ${procRun.team_why}` : '') : undefined}
                />
              </div>
            ) : (
              <div className="cx-hero-inner">
                <div className="cx-hero-mark" aria-hidden="true">
                  <IconSpark width={30} height={30} />
                </div>
                <p className="cx-hero-kicker">심의 시작</p>
                <h1 className="cx-hero-title">어떤 판단이 필요하세요?</h1>
                <p className="cx-hero-clarify">
                  무엇을 고르든 산출은 근거가 붙은 결정 문서입니다 — 프로그램이 아니라 판단(계획·선택·판정)이 나옵니다.
                </p>
                {JOB_GROUPS.filter((g) => g.id !== 'free').map((g) => (
                  <div className="cx-jobgroup cx-jobgroup-wide" key={g.id}>
                    <div className="cx-jobgroup-label">
                      <b>{g.label}</b>
                      <span>{g.hint}</span>
                      <i />
                    </div>
                    <div className="cx-brief-jobs" role="tablist" aria-label={`심의 목적 — ${g.label}`}>
                      {jobsByGroup(g.id).map((j) => (
                        <button
                          type="button"
                          key={j.id}
                          role="tab"
                          aria-selected={job === j.id}
                          className={`cx-brief-job${job === j.id ? ' is-on' : ''}`}
                          onClick={() => setJob(j.id)}
                          title={`산출: ${j.out} · 방법: ${j.engine}`}
                        >
                          <span className="cx-brief-job-top">
                            <span className="cx-brief-job-name">{j.name}</span>
                            {j.engine !== j.id && <span className="cx-brief-job-eng">{j.engine}</span>}
                          </span>
                          <span className="cx-brief-job-when">{j.when}</span>
                        </button>
                      ))}
                    </div>
                  </div>
                ))}
                {jobsByGroup('free').map((j) => (
                  <button
                    type="button"
                    key={j.id}
                    className={`cx-brief-job cx-job-free${job === j.id ? ' is-on' : ''}`}
                    onClick={() => setJob(j.id)}
                    aria-pressed={job === j.id}
                    title={`산출: ${j.out} · 방법: ${j.engine}`}
                  >
                    <span className="cx-brief-job-top">
                      <span className="cx-brief-job-name">{j.name}</span>
                      {j.engine !== j.id && <span className="cx-brief-job-eng">{j.engine}</span>}
                    </span>
                    <span className="cx-brief-job-when">{j.when} · {j.note}</span>
                  </button>
                ))}
                {procRun && <ProcedureRunChip run={procRun} onDrop={() => setProcRun(null)} />}
                {autoRun && <AutoRunChip run={autoRun} onDrop={() => setAutoRun(null)} />}
                <Composer
                  ref={composerRef}
                  dropAnywhere
                  autoFocus
                  placeholder={JOB_BY_ID[job].placeholder}
                  onSubmitText={startPicking}
                />
                <DelibOptsPanel mods={{ on: mods, toggle: toggleMod }} />
                <div className="cx-chips">
                  {SUGGESTIONS_BY_JOB(job).map((p) => (
                    <button type="button" key={p} className="cx-chip" onClick={() => fillPrompt(p)}>
                      {p}
                    </button>
                  ))}
                </div>
                <p className="cx-hero-hint">{JOB_BY_ID[job].note} {FLOW_HINT}</p>
                <p className="cx-hero-sub">
                  의견을 하나 던지면 전문가 에이전트들이 토의로 답합니다. 기록은 서버에 남아 Claude(MCP) 심의와 한곳에 모입니다.
                </p>
              </div>
            )}
          </div>
        ) : (
          <div className="cx-thread" key={activeId ?? 'thread'}>
            <ExportBar threadRef={threadRef} />
            <div ref={threadRef} className="cx-thread-body">
              <MessageList messages={messages} />
            </div>
            <div className="cx-composer-dock">
              {!streaming && messages.some((m) => m.role === 'assistant' && (m.text || m.delib)) && (
                <div className="cx-delib-actions">
                  <button
                    type="button"
                    className="cx-chip"
                    onClick={() => sendMessage(RA_SAVE_PROMPT)}
                    title="이 대화의 심의 내용·결론을 Report Archive 보고서로 저장"
                  >
                    <IconFile className="ico" width={14} height={14} /> RA 보고서로 저장
                  </button>
                  <button
                    type="button"
                    className="cx-chip"
                    onClick={() => sendMessage(RA_TIDY_PROMPT)}
                    title="대화를 결론·근거·미결로 정리해 Report Archive 보고서로 저장 (LLM, 수십 초)"
                  >
                    <IconPencil className="ico" width={14} height={14} /> RA 정리본으로 저장
                  </button>
                </div>
              )}
              <DelibOptsPanel />
              <Composer
                ref={composerRef}
                dropAnywhere
                autoFocus
                placeholder="이어서 질문하거나 의견을 보태세요… (GLM이 심의 로그를 이어받아 답합니다)"
              />
            </div>
          </div>
        )}
      </section>
      {!empty && <ActivityPanel messages={messages} />}
    </div>
  );
}
