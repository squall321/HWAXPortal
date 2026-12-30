// 제품을 선택해 시험용 사본을 만들고 검증 진행 단계와 전후 측정값을 표시한다.
import { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { listSystems } from '../../api/systems.api';
import { Page, PageHeader } from '../../components/ui/Page';
import { findLinks, type VcLink } from './checkParts';
import { ensure, instances, modelUrl, signIn, step, type Product, type Tree } from './step';
import { stages, verify, type Report } from './verify';
import './vc.css';

function message(error: unknown) {
  return error instanceof Error ? error.message : '앱 연결을 확인하세요.';
}
const fmt = (n: number) => n.toLocaleString('ko-KR', { maximumFractionDigits: 6 });
function Results({ report: r }: { report: Report }) {
  const { before, after } = r;
  if (!before) return null;
  const rows: [string, (m: NonNullable<Report['before']>) => string][] = [
    ['부품 / 3D 파일', (m) => m.parts + '개 / ' + m.files + '개'],
    ['윅 / 기둥', (m) => m.wick + '층 / ' + m.posts + '개'],
    ['증기 공간 높이', (m) => fmt(m.vapor) + ' mm'],
    ['VC 외피 차집합', (m) => fmt(m.difference_mm3) + ' mm³'],
    ['하우징 접촉 면적', (m) => fmt(m.contact_area_mm2) + ' mm²'],
    ['하우징 최소 간격', (m) => fmt(m.min_gap_mm) + ' mm'],
    ['하우징 간섭 부피', (m) => fmt(m.interference_volume_mm3) + ' mm³'],
    ['VC와 간섭하는 부품', (m) => m.interferences.length + '개'],
  ];
  return (
    <section className="vc-results">
      <h2>측정 결과</h2>
      <table>
        <thead>
          <tr>
            <th>검사 항목</th>
            <th>기준 사본</th>
            <th>재조립 후</th>
          </tr>
        </thead>
        <tbody>
          {rows.map(([label, value]) => (
            <tr key={label}>
              <th>{label}</th>
              <td>{value(before)}</td>
              <td>{after ? value(after) : '—'}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {([before, after] as const).map(
        (m, i) =>
          m &&
          m.interferences.length > 0 && (
            <details key={i} open>
              <summary>{i ? '재조립 후' : '변경 전'} 간섭 위치</summary>
              {m.interferences.map((hit) => (
                <p key={hit.path}>
                  {hit.path} · {fmt(hit.volume_mm3)} mm³
                </p>
              ))}
            </details>
          ),
      )}
      {r.automatic && (
        <p>열린 3D가 자동 갱신됐습니다. 브라우저가 받은 모든 모델과 STEP 형상이 일치합니다.</p>
      )}
      {r.original && <p>원본 파일 지문과 부품 배치, ThermalForge 기준판이 유지됐습니다.</p>}
    </section>
  );
}

export default function VcPage() {
  const [products, setProducts] = useState<Product[]>([]);
  const [pid, setPid] = useState('');
  const [links, setLinks] = useState<VcLink[]>([]);
  const [link, setLink] = useState<VcLink>();
  const [paths, setPaths] = useState<string[]>([]);
  const [housing, setHousing] = useState('');
  const [length, setLength] = useState('');
  const [thickness, setThickness] = useState('');
  const [notice, setNotice] = useState('포털 연결과 제품 목록을 확인하고 있습니다.');
  const [report, setReport] = useState<Report>();
  const [busy, setBusy] = useState(false);
  const viewer = useRef<HTMLIFrameElement>(null);
  const current = useRef<AbortController>();
  const product = products.find((p) => p.id === pid);

  useEffect(() => {
    const ac = new AbortController();
    async function start() {
      const systems = await listSystems();
      ac.signal.throwIfAborted();
      const missing = ['stepforge', 'thermalforge', 'ccvcdev', 'housingforge'].filter(
        (id) => !systems.some((s) => s.id === id && s.status === 'available'),
      );
      ensure(
        !missing.length,
        '포털 앱 연결 또는 권한을 확인하세요. ' +
          missing.map((s) => (s === 'ccvcdev' ? '개인 ComponentCore' : s)).join(', '),
      );
      await signIn('stepforge', ac.signal);
      const { projects } = await step(ac.signal).request<{ projects: Product[] }>(
        'projects?fields=name&fields=parts&fields=running',
      );
      const sets = projects.filter((p) => p.parts > 1 && !p.name.startsWith('VC_CHECK_'));
      setProducts(sets);
      setNotice(sets.length ? '' : '파싱이 끝난 제품 세트가 없습니다.');
    }
    start().catch((e) => {
      if (!ac.signal.aborted) setNotice(message(e));
    });
    return () => {
      ac.abort();
      current.current?.abort();
    };
  }, []);

  useEffect(() => {
    if (!report?.copy) viewer.current?.removeAttribute('src');
  }, [report?.copy]);

  function selectLink(v?: VcLink, choices = paths) {
    setLink(v);
    setReport(undefined);
    setLength(v ? String(+(v.length + 1).toFixed(6)) : '');
    setThickness(v ? String(+(v.thickness + 0.05).toFixed(6)) : '');
    const matches = choices.filter(
      (p) =>
        p !== v?.path &&
        /(?:^|[ _-])(frame|housing|프레임|하우징)(?:$|[ #_-])/i.test(p.split('/').pop()!),
    );
    setHousing(matches.length === 1 ? matches[0] : '');
  }
  async function selectProduct(id: string) {
    current.current?.abort();
    const ac = new AbortController();
    current.current = ac;
    setPid(id);
    setLinks([]);
    setPaths([]);
    selectLink(undefined, []);
    const item = products.find((p) => p.id === id);
    if (!item) {
      setNotice('');
      return;
    }
    setNotice('세트 배치와 ThermalForge 설계판을 대조하고 있습니다.');
    try {
      const [tree, candidates] = await Promise.all([
        step(ac.signal).project<Tree>(id, 'tree'),
        findLinks(id, item.name, ac.signal),
      ]);
      ac.signal.throwIfAborted();
      const parts = instances(tree).map((p) => p.path);
      const linked = candidates.filter((v) => parts.includes(v.path));
      ensure(
        linked.length,
        '이 개정의 VC 경로와 일치하는 ThermalForge 기준판이 없습니다. 원본은 변경되지 않았습니다.',
      );
      setPaths(parts);
      setLinks(linked);
      selectLink(linked.length === 1 ? linked[0] : undefined, parts);
      setNotice('');
    } catch (e) {
      if (!ac.signal.aborted) setNotice(message(e));
    }
  }
  const enabled =
    product &&
    link &&
    housing &&
    +length > 0 &&
    +thickness > 0 &&
    (+length !== link.length || +thickness !== link.thickness);
  async function run() {
    if (!enabled || !product || !link || busy || !viewer.current) return;
    current.current?.abort();
    const ac = new AbortController();
    current.current = ac;
    setBusy(true);
    try {
      await verify(
        { product, link, housing, length: +length, thickness: +thickness },
        viewer.current,
        ac.signal,
        setReport,
      );
    } finally {
      if (!ac.signal.aborted) setBusy(false);
      ac.abort();
    }
  }
  function download() {
    const result = {
      product,
      vc: link?.path,
      record: link?.key,
      version: link?.version,
      original_step_sha256: link?.sha256,
      original_length_mm: link?.length,
      original_thickness_mm: link?.thickness,
      housing,
      length_mm: +length,
      thickness_mm: +thickness,
      report,
    };
    const url = URL.createObjectURL(
      new Blob([JSON.stringify(result, null, 2)], { type: 'application/json' }),
    );
    const a = document.createElement('a');
    a.href = url;
    a.download = (report?.name ?? 'VC_CHECK') + '.json';
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
  const status = busy
    ? '검증 중'
    : report?.passed
      ? '통과'
      : report?.passed === false
        ? '설계 확인 필요'
        : report
          ? '검증 중단'
          : '실행 전';
  return (
    <Page width="wide" className="vc-check">
      <PageHeader
        title="VC 세트 검증"
        desc="제품 세트의 사본에서만 VC를 교체합니다. 원본과 열 설계판은 유지됩니다."
        actions={<Link to="/apps">앱 목록</Link>}
      />
      <div className="vc-layout">
        <section className="vc-panel">
          <h2>검증 조건</h2>
          <fieldset disabled={busy}>
            <label>
              StepForge 제품 세트
              <select value={pid} onChange={(e) => void selectProduct(e.target.value)}>
                <option value="">제품 세트 선택</option>
                {products.map((p) => (
                  <option key={p.id} value={p.id} disabled={p.running > 0}>
                    {p.name} · {p.parts}개 · {p.id.slice(-6)}
                    {p.running ? ' (작업 중)' : ''}
                  </option>
                ))}
              </select>
            </label>
            {notice && <p role="status">{notice}</p>}
            {links.length > 0 && (
              <>
                <label>
                  VC · ThermalForge 설계판
                  <select
                    value={link ? links.indexOf(link) : ''}
                    onChange={(e) =>
                      selectLink(e.target.value ? links[Number(e.target.value)] : undefined)
                    }
                  >
                    <option value="">VC 자리 선택</option>
                    {links.map((v, i) => (
                      <option key={i} value={i}>
                        {v.key} · {v.version}판 · {v.path.split('/').pop()} · {v.path}
                      </option>
                    ))}
                  </select>
                </label>
                {link && (
                  <>
                    <label>
                      접촉 대상 하우징
                      <select
                        value={housing}
                        onChange={(e) => {
                          setHousing(e.target.value);
                          setReport(undefined);
                        }}
                      >
                        <option value="">하우징 부품 선택</option>
                        {paths
                          .filter((p) => p !== link.path)
                          .map((p) => (
                            <option key={p} value={p}>
                              {p.split('/').pop()} · {p}
                            </option>
                          ))}
                      </select>
                    </label>
                    <details>
                      <summary>선택한 부품 경로</summary>
                      <p>VC · {link.path}</p>
                      <p>하우징 · {housing || '선택 전'}</p>
                    </details>
                    <div className="vc-dims">
                      <label>
                        길이 (mm)
                        <input
                          type="number"
                          min="0"
                          step="any"
                          value={length}
                          onChange={(e) => {
                            setLength(e.target.value);
                            setReport(undefined);
                          }}
                        />
                        <small>기준 {link.length} mm</small>
                      </label>
                      <label>
                        공칭 두께 (mm)
                        <input
                          type="number"
                          min="0"
                          step="any"
                          value={thickness}
                          onChange={(e) => {
                            setThickness(e.target.value);
                            setReport(undefined);
                          }}
                        />
                        <small>기준 {link.thickness} mm</small>
                      </label>
                    </div>
                  </>
                )}
              </>
            )}
            <button
              type="button"
              className="btn-primary"
              onClick={() => void run()}
              disabled={!enabled || busy}
            >
              {busy ? '사본 검증 중…' : '사본 생성 및 검증'}
            </button>
          </fieldset>
          <p>
            시험 사본과 교체용 외피가 StepForge에 남습니다. 검증이 끝날 때까지 탭을 열어 두세요.
          </p>
          <p>선택한 하우징과 면 접촉하고 VC가 다른 부품과 겹치지 않아야 통과합니다.</p>
        </section>
        <section className="vc-panel">
          <h2
            aria-live="polite"
            className={report?.passed ? 'vc-pass' : report?.reason ? 'vc-attention' : ''}
          >
            {status}
            {busy && report ? ' · ' + stages[report.stage] : ''}
          </h2>
          {report?.name && <small>시험 사본 · {report.name}</small>}
          <ol>
            {stages.map((s, i) => (
              <li
                key={s}
                className={
                  !report ? '' : i < report.stage ? 'done' : i === report.stage ? 'active' : ''
                }
              >
                <span>{report && i < report.stage ? '✓' : i + 1}</span>
                {s}
              </li>
            ))}
          </ol>
          {report?.reason && (
            <div className="vc-reason" role="alert">
              {report.reason}
            </div>
          )}
          {report && (
            <div className="vc-links">
              {report.copy && (
                <a href={modelUrl(report.copy)} target="_blank" rel="noreferrer">
                  사본 3D 열기
                </a>
              )}
              {!busy && (
                <button type="button" onClick={download}>
                  결과 JSON 받기
                </button>
              )}
            </div>
          )}
          {report && <Results report={report} />}
        </section>
      </div>
      <iframe
        ref={viewer}
        title="StepForge 검증 사본 3D"
        hidden={!report?.copy || report.stage < 2}
      />
    </Page>
  );
}
