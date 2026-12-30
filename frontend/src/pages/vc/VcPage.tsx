// 제품을 선택해 시험용 사본을 만들고 검증 진행 단계와 전후 측정값을 표시한다.
import { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { listSystems } from '../../api/systems.api';
import { Page, PageHeader } from '../../components/ui/Page';
import { findLinks, previewBaseline, vcChoices, type Choice, type VcLink } from './checkParts';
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
  if (before.solidCount)
    rows.push([
      'VC 실체 수 / 차집합 합계',
      (m) => m.solidCount + '개 / ' + fmt(m.solids_difference_mm3!) + ' mm³',
    ]);
  if (before.placement)
    rows.push(
      ['기준점 XYZ (mm)', (m) => [3, 7, 11].map((i) => fmt(m.placement![i])).join(', ')],
      ['두께 방향 XYZ', (m) => [2, 6, 10].map((i) => fmt(m.placement![i])).join(', ')],
    );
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
      {r.members && r.automatic && (
        <p>
          VC 하위 부품 {r.members.length}개의 조립 경로와 위치·방향, 경로별 STEP 형상을
          확인했습니다. 교체한 부품 정의는 {r.replacements}개입니다.
        </p>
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
  const [choices, setChoices] = useState<Choice[]>([]);
  const [selected, setSelected] = useState('');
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
        !p.startsWith(v?.path + '/') &&
        /(?:^|[ _-])(frame|housing|프레임|하우징)(?:$|[ #_-])/i.test(p.split('/').pop()!),
    );
    setHousing(matches.length === 1 ? matches[0] : '');
  }
  async function choose(value: string, item: Product, options: Choice[], parts: string[]) {
    current.current?.abort();
    const ac = new AbortController();
    current.current = ac;
    setSelected(value);
    setNotice('');
    const chosen = value ? options[Number(value)] : undefined;
    selectLink(chosen?.link, parts);
    if (!chosen || chosen.link) return;
    setNotice('StepForge 원본에서 기준판을 복원하고 실체별 형상을 대조하고 있습니다.');
    try {
      const api = step(ac.signal);
      if (chosen.count) {
        const meta = await api.project<{ vc_assembly_check?: boolean }>(item.id);
        ensure(meta.vc_assembly_check, '조립형 VC를 지원하는 StepForge로 업데이트하세요.');
      }
      const { meta } = await api.part(item.id, chosen.path);
      ensure(
        meta.origin.vc_members?.length === chosen.count,
        '조립 마디와 반출한 부품 수가 다릅니다.',
      );
      const preview = await previewBaseline(
        item.id,
        item.name,
        chosen.path,
        meta.origin,
        meta.artifact.sha256,
        ac.signal,
      );
      ac.signal.throwIfAborted();
      selectLink(preview, parts);
      setNotice('');
    } catch (error) {
      if (!ac.signal.aborted) setNotice(message(error));
    }
  }

  async function selectProduct(id: string) {
    current.current?.abort();
    const ac = new AbortController();
    current.current = ac;
    setPid(id);
    setChoices([]);
    setSelected('');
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
      const assemblies = tree.nodes
        .filter((n) => !n.shape_def_id && (n.kind === 'instance' || n.kind === 'assembly'))
        .map((n) => n.path);
      const options = vcChoices(parts, candidates, assemblies);
      const matches = options.filter((v) => !v.manual);
      setPaths(parts);
      setChoices(options);
      if (matches.length === 1) await choose('0', item, options, parts);
      else
        setNotice(
          matches.length
            ? 'VC가 여럿입니다. 부품 경로와 기준판을 선택하세요.'
            : 'VC 이름을 찾지 못했습니다. 직접 지정에서 VC 전체에 해당하는 조립 마디 또는 단일 부품을 고르세요.',
        );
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
        (saved) => {
          setLink(saved);
          setChoices((items) =>
            items.map((v, i) => (String(i) === selected ? { ...v, link: saved } : v)),
          );
        },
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
      record: link?.key || null,
      version: link?.version || null,
      cad_layer_mode: link?.design.body.cadLayers?.mode,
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
        desc="기준판이 없으면 VC의 STEP 형상과 배치에서 생성합니다. 설계 변경은 제품 사본에만 적용합니다."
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
            {product && choices.length > 0 && (
              <>
                <label>
                  VC · ThermalForge 설계판
                  <select
                    value={selected}
                    onChange={(e) => void choose(e.target.value, product, choices, paths)}
                  >
                    <option value="">VC 자리 선택</option>
                    {choices.map((v, i) => (
                      <option key={i} value={i}>
                        {v.link
                          ? v.link.key + ' · ' + v.link.version + '판'
                          : v.manual
                            ? '직접 지정'
                            : '기준판 생성'}{' '}
                        {v.count ? '· 조립 ' + v.count + '개 ' : ''}· {v.path.split('/').pop()} ·{' '}
                        {v.path}
                      </option>
                    ))}
                  </select>
                </label>
                {link && (
                  <>
                    {(!link.key ||
                      link.proposed ||
                      link.design.body.cadLayers ||
                      link.design.body.cadAxes) && (
                      <div className="vc-reason">
                        <strong>
                          {link.key ? 'STEP에서 복원한 기준판' : '기준판 미리보기 · 저장 전'}
                        </strong>
                        <p>
                          {!link.key &&
                            '검증을 시작하면 ThermalForge에 기준판과 과제 적용을 저장합니다. '}
                          {link.design.body.cadLayers
                            ? 'STEP에서 윅과 기둥을 구분했습니다. ' +
                              (link.design.body.cadLayers.mode === 'walls'
                                ? '벽과 공동은 원본 단면을 따릅니다.'
                                : '벽 두께와 공동은 추정값입니다.')
                            : link.proposed &&
                              '외피와 배치는 STEP에서 읽었습니다. 벽·윅·기둥과 증기 공간은 확인이 필요한 설계 제안입니다.'}
                          {link.design.body.cadAxes &&
                            ' 길이와 두께는 부품의 X축과 Z축을 따라 변경하며 기준점과 방향을 유지합니다.'}
                        </p>
                      </div>
                    )}
                    {link.origin.vc_members && (
                      <details>
                        <summary>
                          VC 구성 부품 {link.origin.vc_members.length}개 · 원래 경로 확인
                        </summary>
                        <ul>
                          {link.origin.vc_members.map((path) => (
                            <li key={path}>{path}</li>
                          ))}
                        </ul>
                      </details>
                    )}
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
                          .filter((p) => p !== link.path && !p.startsWith(link.path + '/'))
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
          <p>시험 사본과 교체용 VC가 StepForge에 남습니다. 검증이 끝날 때까지 탭을 열어 두세요.</p>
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
          {report?.baseline && (
            <p>
              <a href={'/thermalforge/#/vc/' + report.baseline.id} target="_blank" rel="noreferrer">
                {report.baseline.id} · {report.baseline.version}판
              </a>
              {report.baseline.created ? ' 기준판 자동 생성 · 연결 완료' : ' 기존 기준판 연결'}
            </p>
          )}
          {report?.name && <small>시험 사본 · {report.name}</small>}
          {report?.operation && <p role="status">{report.operation}</p>}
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
