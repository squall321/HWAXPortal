// 홈에서 AI 토큰(PAT)을 발급하고 개인 Claude 등록 스니펫을 그 자리에서 복사하는 페이지
import { type FormEvent, useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import {
  createPat,
  fetchOffloadBox,
  fetchPcLlmBox,
  listPats,
  revokePat,
  type OffloadBox,
  type PcLlmBox,
  type PatCreated,
  type PatMeta,
  type ServicePatCreated,
} from '../api/pat.api';
import { fetchHubView, fetchMyAccess, type HubView, type MyAccess } from '../api/access.api';
import { fetchShareBox, type ShareBox } from '../api/interactions.api';
import { useInteractionStatus } from '../lib/useInteractionStatus';
import HubAppsPanel from '../components/HubAppsPanel';
import HubViewPanel from '../components/HubViewPanel';
import ServiceTokenPanel from '../components/ServiceTokenPanel';
import { Page, PageHeader } from '../components/ui/Page';
import { Tabs } from '../components/ui/Tabs';
import { ErrorBanner } from '../components/common/ErrorBanner';
import { RaConnectionCard } from '../components/RaConnectionCard';
import { TestScopeConnectionCard } from '../components/TestScopeConnectionCard';
import { ExternalConnectionCards } from '../components/ExternalConnectionCards';
import { useCan } from '../auth/useCan';
import { useAuth } from '../auth/useAuth';
import { makeSnippets } from '../lib/setupBat';
import '../styles/tokenpage.css';

// 스니펫 값의 <host>는 현재 접속 중인 포털 origin을 그대로 사용한다.
const ORIGIN = window.location.origin;
// 배치·스니펫 생성기는 src/lib/setupBat.ts 에 있다(브라우저 없이 시험하기 위해 떼어 냈다).
const SNIP = makeSnippets(ORIGIN);

function fmtDate(sec: number): string {
  return new Date(sec * 1000).toLocaleString('ko-KR', { dateStyle: 'medium', timeStyle: 'short' });
}

const CERT_URL = `${ORIGIN}/tls/portal.crt`;
// 탭 — 주소 ?tab= 의 값. 없거나 모르는 값이면 개인 토큰. service 는 관리자에게만 있다(아니면 모르는 값과 같다)
const TABS = ['tokens', 'apps', 'service', 'connect'] as const;
type Tab = (typeof TABS)[number];
// 발급 CA 체인 — 리프 대신 이것을 심으면 인증서를 갱신해도 사용자 PC 를 다시 안 만진다.
const CA_URL = `${ORIGIN}/tls/ca.crt`;

// 복사 버튼이 딸린 코드 블록. 각 블록이 스스로 '복사됨' 상태를 관리한다.
function CopyBlock({ label, text }: { label: string; text: string }) {
  const [copied, setCopied] = useState(false);
  const onCopy = async () => {
    try {
      await navigator.clipboard.writeText(text);
    } catch {
      const ta = document.createElement('textarea');
      ta.value = text;
      document.body.appendChild(ta);
      ta.select();
      document.execCommand('copy');
      document.body.removeChild(ta);
    }
    setCopied(true);
    window.setTimeout(() => setCopied(false), 1500);
  };
  return (
    <div className="tok-copy">
      <div className="tok-copy-head">
        <span>{label}</span>
        <button className="btn-secondary tok-btn-sm" onClick={onCopy}>
          {copied ? '복사됨' : '복사'}
        </button>
      </div>
      <pre>{text}</pre>
    </div>
  );
}

// '서버 LLM 에 일 맡기기' 칸 옆 한 줄 — 이 박스의 스위치(docs/token-saving/offload-v2.md 3-4). 모두 꺼져 있으면 켜도 도구가 없다고 말하고,
// 표지를 못 읽은 것은 '모름' 으로 둔다(꺼짐으로 단정하지 않는다 — 에이전트 서버 · 게이트웨이의 새 판이 아직 안 들어온 박스).
const OFFLOAD_PARTS: [keyof OffloadBox, string][] = [
  ['delegate', '위임'],
  ['result_refs', '결과 손잡이'],
  ['result_ask', '결과에 묻기'],
  ['draft', '긴 글'],
  ['transform', '변환'],
];
function offloadNote(box: OffloadBox | null): { text: string; off: boolean } {
  const pick = (want: boolean | null) =>
    OFFLOAD_PARTS.filter(([k]) => (box ? box[k] : null) === want).map(([, label]) => label);
  const [on, off, unknown] = [pick(true), pick(false), pick(null)];
  if (unknown.length === OFFLOAD_PARTS.length)
    return { text: '이 박스에서 켜져 있는지 모름', off: false };
  if (off.length === OFFLOAD_PARTS.length)
    return { text: '이 박스에서 꺼져 있음 — 켜도 도구가 없다', off: true };
  if (on.length === OFFLOAD_PARTS.length) return { text: '이 박스에서 켜져 있음', off: false };
  const parts = [
    ['켜짐', on],
    ['꺼짐', off],
    ['모름', unknown],
  ] as const;
  return {
    text: `이 박스 — ${parts
      .filter(([, l]) => l.length)
      .map(([h, l]) => `${h}: ${l.join(' · ')}`)
      .join(' / ')}`,
    off: false,
  };
}

// '내 Claude 대화를 포털에 공유' 칸 옆 한 줄 — 이 박스가 상호작용 기록을 켰나(docs/interaction-data contract §5). 꺼져 있으면 /hwax-share 가
// 올려도 404 라 켜도 올라가지 않는다고 말한다. 못 읽은 것은 '모름' 이다(꺼짐으로 단정하지 않는다).
function shareNote(box: ShareBox | null): { text: string; off: boolean } {
  if (!box) return { text: '이 박스에서 켜져 있는지 모름', off: false };
  if (!box.portal) return { text: '이 박스에서 꺼져 있음 — 켜도 올라가지 않는다', off: true };
  if (box.capture === false)
    return { text: '이 박스에서 켜져 있음(게이트웨이 share_conversation 도구는 꺼짐)', off: false };
  return { text: '이 박스에서 켜져 있음', off: false };
}

// 배치 없이 인증서로 직접 설정하는 순서(10-20 사용자 요청) — 명령은 생성기(certGuide)가 배치와 같은 파일 · 묶음 본문으로 만든다.
function CertGuide({ token, open }: { token: string | null; open: boolean }) {
  return (
    <details className="tok-guide" open={open}>
      <summary>배치파일 없이 인증서로 직접 설정하기</summary>
      <p className="tok-hint">
        배치파일이 하는 일을 손으로 하는 순서입니다. 받은 인증서를 <code>%USERPROFILE%\.hwax</code> 에
        두고, 이 PC 가 믿는 회사 인증서와 한 파일로 묶은 뒤, 그 파일을{' '}
        <code>NODE_EXTRA_CA_CERTS</code> 로 Claude 에 알려 줍니다. 통신은 그대로 HTTPS 입니다.
      </p>
      {SNIP.certGuide(token).map((s) => (
        <div key={s.label}>
          <CopyBlock label={s.label} text={s.text} />
          <div className="tok-hint">{s.note}</div>
        </div>
      ))}
    </details>
  );
}

export default function TokenPage() {
  // 이 페이지는 PAT 발급과 Report Archive 연결을 함께 담는다 — 권한에 맞는 것만 보인다.
  const canToken = useCan()('feat:api-token');
  // 서비스 토큰 탭(docs/core-link design §2)은 관리자에게만 보인다 — 백엔드가 한 번 더 막는다
  const { user } = useAuth();
  const ix = useInteractionStatus(Boolean(user));
  const isAdmin = Boolean(user?.groups.includes('portal-admin'));
  const [params, setParams] = useSearchParams();
  const q = params.get('tab');
  const tab: Tab = TABS.includes(q as Tab) && (q !== 'service' || isAdmin) ? (q as Tab) : 'tokens';
  const setTab = (t: Tab) => setParams(t === 'tokens' ? {} : { tab: t }, { replace: true });
  const [name, setName] = useState('');
  // 0 = 무기한. 만료로는 안 죽고 폐기로만 죽으므로 기본값으로 두지 않는다.
  const [ttlDays, setTtlDays] = useState(90);
  const [busy, setBusy] = useState(false);
  const [created, setCreated] = useState<PatCreated | null>(null);
  // 방금 발급한 서비스 토큰 — 사람 토큰(created)처럼 이 화면 상태라 탭을 오가도 남는다
  const [svcCreated, setSvcCreated] = useState<ServicePatCreated | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [pats, setPats] = useState<PatMeta[] | null>(null);
  // 포털 인증서 체인이 공개 루트에 닿지 않는가(자체서명·사내 CA) — 그때만 인증서 안내를 띄운다.
  // 공개 CA 인증서로 교체되면 서버가 needs_ca=false 를 돌려주므로 이 블록은 저절로 사라진다.
  const [needsCa, setNeedsCa] = useState(false);
  // 서버가 발급 CA 체인(/tls/ca.crt)을 갖고 있고 그 체인이 리프를 검증하는가. 없으면 **연결 불가**다 —
  // 사내 CA 가 발급한 리프는 신뢰 목록에 넣어도 Node 가 발급자를 요구해 실패한다(실측). 리프로 대신하지 않는다.
  const [caAvailable, setCaAvailable] = useState(false);
  // 심을 파일의 주소 — 새 백엔드는 /tls/ca.crt, 이 커밋 이전 백엔드(새 dist 가 먼저 뜬 창)는 리프뿐이다.
  const [caUrl, setCaUrl] = useState(CERT_URL);
  const [expired, setExpired] = useState(false);
  const [verifyError, setVerifyError] = useState('');
  const [caError, setCaError] = useState('');
  // 판정을 못 한 이유 — null 이면 판정했다. "모름" 은 "정상" 과 같은 화면이면 안 된다(2라운드 검토):
  // 사내 CA 포털에서 판정이 빠지면 인증서 없는 등록이 나가고 Node 는 그대로 죽는다.
  const [tlsUnknown, setTlsUnknown] = useState<string | null>(null);
  // 내 권한 — "이 토큰으로 지금 열리는 플랫폼" 은 권한표에서 도구가 딸린 항목이다.
  const [access, setAccess] = useState<MyAccess | null>(null);
  const [batBusy, setBatBusy] = useState(false);
  const [batError, setBatError] = useState<string | null>(null);
  const [certError, setCertError] = useState<string | null>(null);
  // '허브에 보일 앱' 을 바꾼 횟수 — 같은 탭의 보기 칸이 끈 앱을 뺀 영역 수를 다시 읽는다
  const [hubRev, setHubRev] = useState(0);
  // 설정 배치의 '서버 LLM 에 일 맡기기' 칸(기본 끔)과 이 박스의 스위치(null = 모름 — 못 읽었거나 아직 읽는 중)
  const [offload, setOffload] = useState(false);
  const [offloadBox, setOffloadBox] = useState<OffloadBox | null>(null);
  // 설정 배치의 '내 Claude 대화를 포털에 공유' 칸(기본 끔)과 그 아래 '세션 끝에 자동으로' 칸(기본 끔) · 이 박스의 스위치(null = 모름)
  const [share, setShare] = useState(false);
  const [shareAuto, setShareAuto] = useState(false);
  const [shareBox, setShareBox] = useState<ShareBox | null>(null);
  // 설정 배치의 '목적 보기로 고정' 칸(기본 끔 — docs/mcp-modernize M3 PC 킷 목적 고르기)과 지금 저장된 개인 Claude 보기(null = 모름). 고정하면 연결 머리에
  // portal 대신 purpose:<키>,… 를 단다 — 포털에서 고른 목적을 이 PC 등록에 굳힌다(기본은 포털 설정을 따른다 — C-41).
  const [pinPurpose, setPinPurpose] = useState(false);
  const [hubView, setHubView] = useState<HubView | null>(null);
  const pinKeys =
    hubView && hubView.mode === 'purpose' && hubView.purpose_supported
      ? hubView.purposes.filter((k) => !hubView.unknown_purposes.includes(k))
      : [];
  const pinView = pinPurpose && pinKeys.length > 0 ? `purpose:${pinKeys.join(',')}` : null;
  // PC 에이전트 GLM 길(docs/local-workspace §3.4) — 박스 스위치 · 내 권한(null = 못 읽음 → 칸을 그리지 않는다)과 실행기 배치 만들기 상태
  const [pcLlm, setPcLlm] = useState<PcLlmBox | null>(null);
  const [glmBusy, setGlmBusy] = useState(false);
  const [glmError, setGlmError] = useState<string | null>(null);

  // 인증서만 따로(10-20 사용자 요청) — 배치를 못 쓰는 PC · 손으로 설정하는 사람 몫이라 토큰을 발급하지 않아도 받는다.
  // 링크(<a download>)로 걸지 않고 받아서 PEM 인지 본 뒤 저장한다 — 실패를 화면에 말하고, 오류 응답이 .crt 이름으로 저장되지 않게.
  const downloadCert = async () => {
    setCertError(null);
    try {
      const r = await fetch(caUrl);
      if (!r.ok) throw new Error(`인증서를 받지 못했습니다 (HTTP ${r.status}).`);
      const pem = await r.text();
      if (!pem.includes('-----BEGIN CERTIFICATE-----'))
        throw new Error('서버가 인증서가 아닌 것을 돌려줬습니다 — 운영자에게 알리세요.');
      const url = URL.createObjectURL(new Blob([pem], { type: 'application/x-x509-ca-cert' }));
      const a = document.createElement('a');
      a.href = url;
      a.download = 'hwax-portal.crt';
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      setCertError(err instanceof Error ? err.message : '인증서를 받지 못했습니다.');
    }
  };

  // 배치에 심을 포털 인증서(PEM) — 공개 루트에 닿는 포털이면 null. 설정 배치와 실행기 배치가 같은 것을 심는다.
  const portalPem = async (): Promise<string | null> => {
    if (!needsCa) return null;
    if (!caAvailable)
      throw new Error(
        '서버에 발급 CA 체인이 없어 연결 설정을 만들 수 없습니다 — 운영자 조치가 필요합니다.',
      );
    const r = await fetch(caUrl);
    if (!r.ok) throw new Error(`인증서를 받지 못했습니다 (HTTP ${r.status}).`);
    return r.text();
  };

  const saveBat = (bat: string, filename: string) => {
    const url = URL.createObjectURL(new Blob([bat], { type: 'application/octet-stream' }));
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    a.click();
    URL.revokeObjectURL(url);
  };

  // 배치파일은 브라우저에서 만든다 — 평문 토큰을 가진 곳이 여기뿐이라, 서버에 한 번만
  // 내려받게 하는 별도 상태를 두지 않아도 '발급 순간에만 가능'이 자연히 성립한다.
  const downloadBat = async () => {
    if (!created || batBusy) return;
    setBatBusy(true);
    setBatError(null);
    try {
      const pem = await portalPem();
      // 사내 프록시는 박스 설정을 발급 응답으로 받는다(공개 리포에 주소를 두지 않는다 — 11-24).
      const bat = SNIP.buildSetupBat(
        created.token,
        created.name,
        pem,
        created.fallback_proxy ?? null,
        offload,
        share ? (shareAuto ? 'auto' : 'command') : 'off',
        pinView,
      );
      saveBat(bat, 'hwax-claude-setup.bat');
    } catch (err) {
      setBatError(err instanceof Error ? err.message : '배치파일을 만들지 못했습니다.');
    } finally {
      setBatBusy(false);
    }
  };

  // 「Claude Code 를 사내 GLM 으로」 — 실행기(%USERPROFILE%\.hwax\hwax-glm.cmd)를 쓰는 배치. 설정 배치처럼 이 화면의 평문 토큰으로만 만든다.
  const downloadGlmBat = async () => {
    if (!created || glmBusy) return;
    setGlmBusy(true);
    setGlmError(null);
    try {
      saveBat(SNIP.buildGlmBat(created.token, created.name, await portalPem()), 'hwax-glm-setup.bat');
    } catch (err) {
      setGlmError(err instanceof Error ? err.message : '배치파일을 만들지 못했습니다.');
    } finally {
      setGlmBusy(false);
    }
  };

  const refresh = () => {
    listPats()
      .then(setPats)
      .catch(() => setError('토큰 목록을 불러오지 못했습니다.'));
  };

  useEffect(() => {
    refresh();
    // 실패는 무시한다 — 안내가 안 뜰 뿐이고 토큰 발급 자체를 막을 이유가 없다.
    fetch(`${ORIGIN}/tls/info`)
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => {
        if (!d) {
          setTlsUnknown('서버가 인증서 정보를 주지 않았습니다');
          return;
        }
        // 옛 백엔드(ca_available 없음)에는 /tls/ca.crt 가 없다 — 자체서명 리프를 그대로 쓴다.
        const legacy = d.ca_available === undefined;
        setNeedsCa(Boolean(legacy ? d.self_signed : d.needs_ca));
        setCaAvailable(Boolean(legacy ? d.self_signed : d.ca_available));
        setCaUrl(legacy ? CERT_URL : CA_URL);
        setExpired(Boolean(d.expired));
        setVerifyError(String(d.verify_error || ''));
        setCaError(String(d.ca_error || ''));
        setTlsUnknown(
          !legacy && d.verified === false
            ? `서버가 인증서 체인을 판정하지 못했습니다${d.verify_error ? ` (${String(d.verify_error)})` : ''}`
            : null,
        );
      })
      .catch(() => setTlsUnknown('인증서 정보를 불러오지 못했습니다'));
    fetchMyAccess()
      .then(setAccess)
      .catch(() => {});
    // 못 읽으면 '모름' 으로 둔다 — 칸은 그대로 보이고 배치도 만든다
    fetchOffloadBox()
      .then(setOffloadBox)
      .catch(() => {});
    fetchShareBox()
      .then(setShareBox)
      .catch(() => {});
    // 못 읽으면 칸을 그리지 않는다(PC 에이전트 GLM 길 — 꺼짐과 같다)
    fetchPcLlmBox()
      .then(setPcLlm)
      .catch(() => {});
    // 못 읽으면(게이트웨이 불통) 목적 고정 칸이 꺼진 채로 보인다 — 배치는 포털 설정을 따르는 종전 꼴로 만든다
    fetchHubView()
      .then(setHubView)
      .catch(() => {});
  }, []);

  const onCreate = async (e: FormEvent) => {
    e.preventDefault();
    const trimmed = name.trim();
    if (!trimmed || busy) return;
    setBusy(true);
    setError(null);
    try {
      // 청중(audiences)을 **보내지 않는다.** 서버 기본값(config.pat_default_audiences)이 실리고,
      // 그 한 장이 MCP 도구와 하위 사이트 REST 를 함께 덮는다. 여기서 목록을 적으면 서버가
      // 사이트를 늘려도 이 화면이 낸 토큰만 옛 범위에 갇힌다 — 종전에 `['mcp-gateway']` 를
      // 박아 두어서 이미 살아 있던 REST 프록시를 아무도 쓸 수 없었다.
      const pat = await createPat({
        name: trimmed,
        scopes: ['read', 'write'],
        ttl_days: ttlDays,
      });
      setCreated(pat);
      setName('');
      refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : '토큰 발급에 실패했습니다.');
    } finally {
      setBusy(false);
    }
  };

  const onRevoke = async (jti: string) => {
    setError(null);
    try {
      await revokePat(jti);
      if (created?.jti === jti) setCreated(null); // 방금 발급한 토큰을 폐기하면 표시도 지운다
      refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : '토큰 폐기에 실패했습니다.');
    }
  };

  // 운영자 조치 전에는 어떤 등록도 연결되지 않는 상태 — 배치파일·스니펫을 함께 잠근다. 잠근 채로
  // 스니펫만 남기면 "연결 불가" 바로 아래에 존재하지 않을 인증서 경로를 든 명령이 나간다(2라운드 검토).
  // "모름"(판정 못 함·응답 없음)도 잠근다 — 모름 상태에서 낸 등록은 검증 안 된 인증서나 인증서 없는 등록이라
  // 경고문과 실제 동작이 서로 반대였다(3라운드 검토). 판정이 되면 다시 열면 된다.
  const blocked = tlsUnknown !== null || expired || (needsCa && !caAvailable);

  // API 토큰 권한 없이 Report Archive 권한이나 외부 연결 권한(feat:connect)으로 들어온 사람 — PAT 발급부는 감추고 연결만 남긴다.
  // (이 페이지가 RA 연결·내 조직 선택을 함께 담고 있어서 열어 준 것이다.)
  if (!canToken) {
    return (
      <Page className="tok-page">
        <PageHeader
          title="연결 설정"
          desc="외부 서비스 계정 · 토큰을 연결합니다."
        />
        <p className="tok-note">
          개인 Claude·스크립트용 API 토큰(PAT)은 <b>API 토큰 · MCP 개인 연결</b> 권한이 있어야
          발급됩니다. <Link to="/access?need=feat:api-token">내 권한에서 요청 →</Link>
        </p>
        <RaConnectionCard />
        <TestScopeConnectionCard />
        <ExternalConnectionCards />
      </Page>
    );
  }

  const live = pats?.filter((p) => !p.revoked).length;

  return (
    <Page className="tok-page">
      <PageHeader
        title="개인 토큰"
        desc={
          <>
            개인 Claude(Claude Code · Claude Desktop)와 챗을 HWAX에 연결할 개인 접근 토큰(PAT)을
            발급합니다. 토큰은 발급 직후 <b>한 번만</b> 표시되니 그 자리에서 복사해 두세요.
          </>
        }
      />
      {/* 수집 사실을 숨기지 않는다 — 이 박스가 상호작용 기록을 켰을 때만(docs/interaction-data contract §7) */}
      {ix && <p className="tok-note">{ix.notice}</p>}

      {/* 성격이 다른 셋을 한 줄로 쌓아 '내 토큰' 이 맨 아래에 묻혀 있었다 — 탭으로 나눈다(docs/ui-refresh 단계 4).
          탭은 주소(?tab=)에 남아 안내문·북마크가 바로 그 탭을 열 수 있다. 방금 발급한 토큰은 이 컴포넌트 상태라 탭을 오가도 남는다. */}
      <Tabs
        label="개인 토큰 화면"
        value={tab}
        onChange={setTab}
        tabs={[
          { key: 'tokens', label: '개인 토큰', count: live || undefined },
          { key: 'apps', label: '허브에 보일 앱' },
          // 외부 연결 앞에 둔다 — 화면 점검(e2e/ui.spec.ts)이 End 로 마지막 탭(외부 연결)을 연다
          ...(isAdmin ? [{ key: 'service' as const, label: '서비스 토큰' }] : []),
          { key: 'connect', label: '외부 연결' },
        ]}
      >
        {/* 개인 Claude 보기(전체 · 묶음 · 가벼운 — docs/request-1029 E-4)는 앱 끄기와 같은 탭 위에 둔다. 끄기를 바꾸면 보기의 영역 수를 다시 읽는다 */}
        {tab === 'apps' && (
          <>
            <HubViewPanel rev={hubRev} onChange={setHubView} />
            <HubAppsPanel onChanged={() => setHubRev((n) => n + 1)} />
          </>
        )}
        {tab === 'connect' && (
          <>
            <RaConnectionCard />
            <TestScopeConnectionCard />
            <ExternalConnectionCards />
          </>
        )}
        {tab === 'service' && <ServiceTokenPanel created={svcCreated} onCreated={setSvcCreated} />}
        {tab === 'tokens' && (
          <>
            {error && <ErrorBanner message={error} />}

            <section className="tok-sec">
              <h2>새 토큰 발급</h2>
              <form onSubmit={onCreate} className="tok-form">
                <input
                  id="tok-name"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="토큰 이름 (예: my-laptop-claude)"
                  aria-label="토큰 이름"
                  maxLength={80}
                />
                <select
                  id="tok-ttl"
                  value={ttlDays}
                  onChange={(e) => setTtlDays(Number(e.target.value))}
                  aria-label="토큰 수명"
                  title="토큰 수명"
                >
                  <option value={30}>30일</option>
                  <option value={90}>90일</option>
                  <option value={365}>1년</option>
                  <option value={0}>무기한</option>
                </select>
                <button type="submit" className="btn-primary" disabled={busy || !name.trim()}>
                  {busy ? '발급 중…' : '토큰 발급'}
                </button>
              </form>
              {ttlDays === 0 && (
                <p className="tok-hint">
                  무기한 토큰은 <b>스스로 만료되지 않습니다</b>. 유출되면 아래 목록에서 <b>폐기</b>
                  하는 것이 유일한 차단 수단이니, 배치파일·설정에 넣어 두는 용도로만 쓰고 안 쓰게
                  되면 바로 폐기하세요.
                </p>
              )}
            </section>

            {/* 인증서만 — 토큰을 새로 발급하지 않아도 받는다(이미 등록한 설정에 인증서만 넣을 때 · 배치를 못 쓰는 PC).
                발급하면 이 칸 대신 아래 발급 상자가 같은 버튼과 안내를 토큰을 넣어 보여 준다. */}
            {!created && needsCa && !blocked && (
              <section className="tok-sec">
                <h2>포털 인증서</h2>
                <p className="tok-muted">
                  이 포털의 인증서는 공개 루트에 닿지 않아 Claude(Node)에 따로 알려 줘야 합니다. 새
                  토큰을 발급하면 나오는 배치파일이 알아서 심습니다 — 배치를 못 쓰는 PC 이거나 이미
                  등록한 설정에 인증서만 넣을 때 여기서 받으세요.
                </p>
                <div className="tok-actions">
                  <button
                    type="button"
                    className="btn-secondary"
                    onClick={() => void downloadCert()}
                  >
                    인증서 내려받기 (.crt)
                  </button>
                </div>
                {certError && <div className="tok-danger">{certError}</div>}
                <CertGuide token={null} open={false} />
              </section>
            )}

            {created && (
              <section className="tok-created">
                <div className="tok-created-title">
                  지금만 보이는 토큰 — 이 화면을 벗어나면 다시 볼 수 없습니다. 반드시 복사하세요.
                </div>
                <CopyBlock label={`토큰 (${created.name})`} text={created.token} />

                <h3>개인 Claude에 등록</h3>
                <div className="tok-setup">
                  <b>윈도우라면 이것만 받아서 실행하세요.</b> 인증서 설치와 Claude 등록을 한 번에
                  끝냅니다. 이 파일에는 위 토큰이 들어 있어 <b>지금 이 화면에서만</b> 만들 수
                  있습니다.
                  {/* 한쪽에만 등록하면 다른 쪽에 안 보인다 — 데스크톱 앱의 Code 탭만 쓰는 사람이 빠졌었다(docs/sso-delegation D-9·D-11). */}
                  <div className="tok-hint">
                    데스크톱 앱 안의 Claude Code 는 데스크톱 설정(<code>claude_desktop_config.json</code>)이
                    아니라 Claude Code 사용자 설정(보통 <code>%USERPROFILE%\.claude.json</code> —{' '}
                    <code>CLAUDE_CONFIG_DIR</code> 이 있으면 그 아래)을 씁니다 — 배치파일이 둘 다
                    등록합니다(<code>claude</code> 명령이 없어도).
                  </div>
                  {tlsUnknown && (
                    <div className="tok-warn">
                      <b>인증서 판정을 못 했습니다</b> — {tlsUnknown}. 판정이 될 때까지 연결
                      설정(배치파일·등록 명령)을 만들지 않습니다 — 모르는 채로 만든 등록은 인증서가
                      빠지거나 검증 안 된 것이 들어갑니다. 잠시 뒤 이 화면을 새로 고쳐 다시
                      확인하세요.
                    </div>
                  )}
                  {!tlsUnknown && needsCa && !expired && (
                    <div className="tok-muted">
                      이 포털의 인증서는 공개 루트에 닿지 않습니다(자체서명 또는 사내 CA).
                      브라우저는 경고를 눌러 넘어갈 수 있지만 Claude(Node)는 그러지 못해, 인증서
                      없이 등록하면 <code>SELF_SIGNED_CERT_IN_CHAIN</code>·
                      <code>UNABLE_TO_VERIFY_LEAF_SIGNATURE</code> 로 연결이 실패합니다. 배치파일이
                      발급 CA 체인을 <code>%USERPROFILE%\.hwax</code> 에 심고 그 경로를 등록에 함께
                      넣습니다. 통신은 그대로 HTTPS 입니다.
                      {verifyError && (
                        <div className="tok-small">
                          판정 근거: <code>{verifyError}</code>
                        </div>
                      )}
                    </div>
                  )}
                  {expired && (
                    <div className="tok-danger">
                      <b>포털 인증서가 만료됐습니다.</b> CA 를 심어도 연결되지 않습니다 — 운영자가
                      인증서를 갱신해야 합니다. 그때까지 아래 배치파일은 만들지 않습니다.
                    </div>
                  )}
                  {!tlsUnknown && needsCa && !caAvailable && !expired && (
                    <div className="tok-danger">
                      <b>
                        서버에 발급 CA 체인이 없어 개인 Claude(Node)는 지금 이 포털에 연결할 수
                        없습니다.
                      </b>{' '}
                      사내 CA 가 발급한 리프 인증서는 신뢰 목록에 넣어도 Node 가 발급자를 요구해
                      실패하므로 리프로 대신하지 않습니다. 운영자가 <code>TLS_CERT_PATH</code> 를
                      fullchain 으로 두거나 <code>TLS_CA_PATH</code> 를 주면 이 화면이 CA 체인을
                      심는 배치파일을 냅니다.
                      {caError && (
                        <>
                          {' '}
                          서버 사유: <code>{caError}</code>
                        </>
                      )}
                    </div>
                  )}
                  {/* 서버 LLM 에 일 맡기기(토큰 절감 2판 E — docs/token-saving/offload-v2.md 3-4). 박스가 꺼져 있어도 칸은 보이고 그 사실을 옆에 말한다 */}
                  <div className="tok-offload">
                    <label>
                      <input
                        type="checkbox"
                        checked={offload}
                        onChange={(e) => setOffload(e.target.checked)}
                      />
                      서버 LLM 에 일 맡기기(토큰 절약)
                    </label>
                    {(() => {
                      const note = offloadNote(offloadBox);
                      return (
                        <span className={note.off ? 'tok-offload-box is-off' : 'tok-offload-box'}>
                          {note.text}
                        </span>
                      );
                    })()}
                    {offload && (
                      <div className="tok-hint">
                        배치가 ① Claude Code 명령 <code>/hwax-ask</code>(조사를 서버에 맡기기) ·{' '}
                        <code>/hwax-draft</code>(긴 글을 서버가 쓰기)를{' '}
                        <code>%USERPROFILE%\.claude\commands</code> 에 두고 ②{' '}
                        <code>%USERPROFILE%\.claude\CLAUDE.md</code> 의 표지 두 줄 사이에 규칙
                        묶음을 넣습니다(<code>CLAUDE_CONFIG_DIR</code> 이 있으면 그 아래). 칸을 끄고
                        받은 배치를 다시 실행하면 둘을 걷습니다 — CLAUDE.md 는 표지 사이 밖을
                        건드리지 않습니다.
                      </div>
                    )}
                    {/* 결과 손잡이 머리(docs/request-1125 P-1 — 사용자 결정 11-28) — 칸과 상관없이 배치 · 등록 명령이 늘 단다. 박스 스위치가 꺼져 있으면 아무 일도 없다 */}
                    <div className="tok-hint">
                      배치 · 등록 명령은 Claude Code · Desktop 연결에 <code>X-HWAX-Result: ref</code> 머리를
                      늘 답니다. 이 박스의 결과 손잡이(<code>GATEWAY_RESULT_REFS</code>)가 켜져 있을 때만 큰
                      도구 결과를 앞머리와 손잡이(ref)로 받고, 꺼져 있으면 아무 일도 없습니다(결과는 원문
                      그대로).{' '}
                      {offloadBox?.result_refs === true
                        ? '지금 이 박스: 켜짐.'
                        : offloadBox?.result_refs === false
                          ? '지금 이 박스: 꺼짐 — 머리만 있고 아무 일도 없습니다.'
                          : '지금 이 박스: 모름.'}
                    </div>
                  </div>
                  {/* 내 Claude 대화를 포털에 공유(docs/interaction-data contract §5 — 사람이 스스로 보낸다, IX-3). 박스가 꺼져 있어도 칸은 보이고 그 사실을 옆에 말한다 */}
                  <div className="tok-offload tok-share">
                    <label>
                      <input type="checkbox" checked={share} onChange={(e) => setShare(e.target.checked)} />
                      내 Claude 대화를 포털에 공유
                    </label>
                    {(() => {
                      const note = shareNote(shareBox);
                      return (
                        <span className={note.off ? 'tok-offload-box is-off' : 'tok-offload-box'}>
                          {note.text}
                        </span>
                      );
                    })()}
                    {share && (
                      <>
                        <label className="tok-share-auto">
                          <input
                            type="checkbox"
                            checked={shareAuto}
                            onChange={(e) => setShareAuto(e.target.checked)}
                          />
                          Claude Code 세션이 끝날 때마다 자동으로 올리기
                        </label>
                        <div className="tok-hint">
                          배치가 올리는 작은 PowerShell(<code>%USERPROFILE%\.hwax\hwax-share.ps1</code>)과 Claude Code
                          명령 <code>/hwax-share</code>(지금 세션의 기록 파일을 이 포털의 내 기록으로 올린다)를 둡니다.
                          {shareAuto && (
                            <>
                              {' '}사용자 설정(<code>settings.json</code>)에 세션 끝(<code>SessionEnd</code>) 훅도 답니다.
                            </>
                          )}{' '}
                          토큰은 배치가 등록한 hwax 연결의 것을 그대로 읽고, 올리기 전에 토큰 · 키를 가립니다. 같은 세션을 다시 올리면
                          덮어씁니다. 칸을 끄고 받은 배치를 다시 실행하면 넣은 것을 걷습니다.
                        </div>
                      </>
                    )}
                  </div>
                  {/* 목적 보기로 고정(docs/mcp-modernize M3) — 기본은 포털 설정을 따른다(머리 portal). 고르면 지금 저장된 목적을 이 PC 등록의 머리에 굳힌다 */}
                  <div className="tok-offload tok-pin">
                    <label>
                      <input
                        type="checkbox"
                        checked={pinPurpose && pinKeys.length > 0}
                        disabled={pinKeys.length === 0}
                        onChange={(e) => setPinPurpose(e.target.checked)}
                      />
                      이 PC 의 개인 Claude 를 지금 고른 목적 보기로 고정
                    </label>
                    <span className={pinKeys.length > 0 ? 'tok-offload-box' : 'tok-offload-box is-off'}>
                      {pinKeys.length > 0
                        ? `고를 목적 ${pinKeys.length}개 — ${pinKeys.join(', ')}`
                        : "먼저 '허브에 보일 앱' 탭의 개인 Claude 보기에서 목적을 골라 저장하세요."}
                    </span>
                    {pinPurpose && pinKeys.length > 0 && (
                      <div className="tok-hint">
                        연결 머리를 <code>X-HWAX-View: {pinView}</code> 로 답니다 — 이 PC 등록은 포털에서 보기를 바꿔도 이
                        목적만 싣습니다. 포털 설정을 다시 따르게 하려면 칸을 끄고 받은 배치를 다시 실행한 뒤, 등록 설정에 남은 그
                        머리를 <code>portal</code> 로 바꾸거나 지웁니다(CLI 로 등록한 PC 는 배치가 다시 등록해 저절로 바뀝니다).
                      </div>
                    )}
                  </div>
                  <div className="tok-actions">
                    <button
                      type="button"
                      className="btn-primary"
                      onClick={() => void downloadBat()}
                      disabled={batBusy || blocked}
                      title={
                        blocked
                          ? tlsUnknown
                            ? '인증서 판정이 될 때까지 만들지 않습니다'
                            : '운영자 조치 전에는 연결되지 않습니다'
                          : undefined
                      }
                    >
                      {batBusy ? '만드는 중…' : '설정 배치파일 내려받기 (.bat)'}
                    </button>
                    {needsCa && !blocked && (
                      <button
                        type="button"
                        className="btn-secondary"
                        onClick={() => void downloadCert()}
                      >
                        인증서 내려받기 (.crt)
                      </button>
                    )}
                  </div>
                  {batError && <div className="tok-danger">{batError}</div>}
                  {certError && <div className="tok-danger">{certError}</div>}
                </div>
                {blocked ? (
                  <p className="tok-muted">
                    {tlsUnknown
                      ? '인증서 판정이 되면 이 화면을 다시 열어 등록 명령을 받으세요.'
                      : '운영자 조치 뒤 이 화면을 다시 열면 등록 명령이 나옵니다.'}{' '}
                    토큰 자체는 유효합니다 — 등록만 뒤로 미룹니다.
                  </p>
                ) : needsCa ? (
                  // 인증서가 드는 포털 — Claude Code · Desktop 조각은 안내의 ④⑤다(배치와 같은 묶음 경로, Desktop 은 자리표시자).
                  <CertGuide token={created.token} open />
                ) : (
                  <>
                    <CopyBlock
                      label="Claude Code (터미널)"
                      text={SNIP.claudeCodeSnippet(created.token, pinView)}
                    />
                    <CopyBlock
                      label="Claude Desktop (claude_desktop_config.json)"
                      text={SNIP.claudeDesktopSnippet(created.token, null, pinView)}
                    />
                  </>
                )}

                {/* PC 에이전트 GLM 길(docs/local-workspace §3.4) — 박스가 켰고 운영자가 이 사람에게 준 때만. 창구가 다시 본다 */}
                {pcLlm?.enabled && pcLlm.eligible && (
                  <>
                    <h3>Claude Code 를 사내 GLM 으로</h3>
                    <div className="tok-setup">
                      <b>내 PC 의 Claude Code 를 모델만 사내 GLM 으로 띄우는 실행기(hwax-glm)입니다.</b> 로컬 파일 ·
                      HWAX MCP 도구는 지금처럼 쓰고, Claude 토큰은 쓰지 않습니다. 이 파일에도 위 토큰이 들어 있어{' '}
                      <b>지금 이 화면에서만</b> 만들 수 있습니다.
                      <div className="tok-hint">
                        윈도우 — 받은 배치를 실행하면 <code>%USERPROFILE%\.hwax\hwax-glm.cmd</code> 를 쓰고 그 폴더를 사용자
                        PATH 에 더합니다. 새 터미널에서 <code>hwax-glm</code> 으로 띄웁니다. <b>보통 <code>claude</code> 는 그대로
                        Claude 입니다</b> — 실행기로 띄운 창만 GLM 입니다.
                      </div>
                      <div className="tok-hint">
                        <b>Claude Desktop 은 모델을 바꿀 수 없어 이 길에 없습니다</b> — Claude Code(터미널 CLI)만입니다. VS Code
                        확장은 그 확장의 환경 변수 설정에 아래 셸 꼴과 같은 값을 넣습니다.
                      </div>
                      <div className="tok-actions">
                        <button
                          type="button"
                          className="btn-primary"
                          onClick={() => void downloadGlmBat()}
                          disabled={glmBusy || blocked}
                          title={blocked ? '인증서 판정 · 운영자 조치 전에는 만들지 않습니다' : undefined}
                        >
                          {glmBusy ? '만드는 중…' : '실행기 배치파일 내려받기 (.bat)'}
                        </button>
                      </div>
                      {glmError && <div className="tok-danger">{glmError}</div>}
                    </div>
                    {!blocked && (
                      <CopyBlock
                        label="macOS · Linux (bash · zsh) — 셸 설정 파일에 붙여 넣는 hwax-glm 함수"
                        text={SNIP.glmShellSnippet(created.token, needsCa)}
                      />
                    )}
                  </>
                )}

                <h3>챗을 토큰으로 호출 (curl)</h3>
                <CopyBlock label="POST /agent/chat" text={SNIP.chatCurlSnippet(created.token)} />
              </section>
            )}

            <section className="tok-sec">
              <h2>내 토큰</h2>
              {pats === null ? (
                <p className="tok-muted">불러오는 중…</p>
              ) : pats.length === 0 ? (
                <div className="tok-empty">
                  <b>아직 발급한 토큰이 없습니다.</b>
                  <span>
                    위 칸에 이름(예: 내 노트북 Claude)을 적고 <b>토큰 발급</b>을 누르세요. 개인
                    Claude 에 바로 등록하는 배치파일·명령이 함께 나옵니다.
                  </span>
                  <button
                    type="button"
                    className="btn-secondary tok-btn-sm"
                    onClick={() => document.getElementById('tok-name')?.focus()}
                  >
                    이름 적으러 가기
                  </button>
                </div>
              ) : (
                <div className="tok-table-wrap">
                  <table className="tok-table">
                    <thead>
                      <tr>
                        <th>이름</th>
                        <th>생성</th>
                        <th>만료</th>
                        <th>jti</th>
                        <th aria-label="동작"></th>
                      </tr>
                    </thead>
                    <tbody>
                      {pats.map((p) => (
                        <tr key={p.jti} className={p.revoked ? 'is-revoked' : undefined}>
                          <td>
                            {p.name}
                            {p.parent_jti && (
                              <span
                                className="tok-badge is-derived"
                                title={`원 토큰(${p.parent_jti})에서 바꿔 받은 토큰 — 리스크 앱 같은 앱이 자동으로 받습니다. 원 토큰을 폐기하면 함께 폐기됩니다.`}
                              >
                                교환으로 생김
                              </span>
                            )}
                            {p.revoked && <span className="tok-badge">폐기됨</span>}
                          </td>
                          <td>{fmtDate(p.created)}</td>
                          <td>
                            {/* 무기한은 100년 뒤 만료로 발급된다 — 2126년 날짜를 그대로 보여주면
                                읽는 사람이 오작동으로 읽는다. 10년 넘게 남았으면 무기한이다. */}
                            {p.exp - Date.now() / 1000 > 10 * 365 * 86400
                              ? '무기한'
                              : fmtDate(p.exp)}
                          </td>
                          <td className="tok-jti">{p.jti}</td>
                          <td className="tok-cell-act">
                            {!p.revoked && (
                              <button
                                className="btn-secondary tok-btn-sm"
                                onClick={() => void onRevoke(p.jti)}
                              >
                                폐기
                              </button>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>

            {access &&
              (() => {
                // 도구가 딸린 항목만 — 타일뿐인 플랫폼은 토큰과 무관하다. 기능도 하나 있다(전문가 심의).
                // tools 필드가 없으면(이 커밋 이전 백엔드가 새 dist 를 내는 창) '모름' 이다 — "없다" 로 단정하지 않는다.
                const allRows = [...access.platforms, ...access.features];
                if (!allRows.every((r) => typeof r.tools === 'boolean')) return null;
                const rows = allRows.filter((r) => r.tools);
                const opened = rows.filter((r) => r.allowed);
                const closed = rows.filter((r) => !r.allowed);
                return (
                  <section className="tok-sec">
                    <h2>이 토큰으로 지금 열리는 플랫폼</h2>
                    <p className="tok-muted">
                      토큰은 하나고 범위는 내 권한이 정합니다 — 권한이 늘면 이미 발급한 토큰에도
                      그대로 붙습니다.
                    </p>
                    {opened.length === 0 ? (
                      <p className="tok-muted">
                        지금은 열리는 플랫폼이 없습니다 — 토큰을 받아도 도구가 붙지 않습니다.
                      </p>
                    ) : (
                      <div className="tok-chips">
                        {opened.map((r) => (
                          <span key={r.key} title={r.reason} className="tok-chip">
                            {r.label}
                          </span>
                        ))}
                      </div>
                    )}
                    {closed.length > 0 && (
                      <p className="tok-muted">
                        닫힌 것 {closed.length}개 — {closed.map((r) => r.label).join(' · ')}.{' '}
                        {/* need= 는 그 행을 강조하고 "○○ 권한이 없어 이 화면으로 왔습니다" 배너를 띄운다 —
                            닫힌 것이 여럿이면 첫 항목을 집어 주는 것은 거짓말이 된다(실측으로 봤다). 하나일 때만 집는다. */}
                        <Link
                          to={
                            closed.length === 1
                              ? `/access?need=${encodeURIComponent(closed[0].key)}`
                              : '/access'
                          }
                        >
                          내 권한에서 요청 →
                        </Link>
                      </p>
                    )}
                  </section>
                );
              })()}
          </>
        )}
      </Tabs>
    </Page>
  );
}
