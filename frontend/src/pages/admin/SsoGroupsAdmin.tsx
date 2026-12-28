// SSO 가 보낸 그룹 보기(관리자) — 한 사람이 받은 값 전부와 그룹별 인원수. 보기만 하고 권한에는 쓰지 않는다(docs/sso-groups-view)
import { useEffect, useState } from 'react';
import {
  fetchSsoGroups,
  fetchSsoGroupTally,
  type LocalUserRow,
  type SsoGroups,
  type SsoGroupTally,
} from '../../api/auth.api';

const FIRST = 200; // 처음에 그리는 줄 수 — 그룹이 수천 개여도 화면이 멈추지 않게

const at = (iso: string) => new Date(iso).toLocaleString();

/** 사용자 목록의 'SSO 그룹' 칸 — 개수만. 값은 눌러야 펼쳐진다. */
export function SsoGroupsCell({ row, open, onToggle }: { row: LocalUserRow; open: boolean; onToggle: () => void }) {
  if (!row.sso_groups_at)
    return (
      <span className="adm-muted" title="이 기능을 켠 뒤로 SSO 로그인한 적이 없습니다.">
        —
      </span>
    );
  const none = row.sso_groups_count == null;
  return (
    <button
      type="button"
      className="adm-linkbtn adm-nowrap"
      aria-expanded={open}
      title={none ? '로그인했지만 SSO 응답에 그룹 항목이 없었습니다.' : undefined}
      onClick={onToggle}
    >
      {none ? '항목 없음' : `${row.sso_groups_count}개`}
    </button>
  );
}

/** 한 사람이 마지막 로그인 때 받은 그룹 전부. */
export function SsoGroupsDetail({ email }: { email: string }) {
  const [data, setData] = useState<SsoGroups | null>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => {
    let gone = false;
    fetchSsoGroups(email)
      .then((d) => !gone && setData(d))
      .catch((e: unknown) => !gone && setErr(e instanceof Error ? e.message : '불러오기 실패'));
    return () => {
      gone = true;
    };
  }, [email]);

  return (
    <div className="adm-box is-tight">
      <strong>{email} — SSO 가 보낸 그룹</strong>
      {err && <p className="adm-err">⚠ {err}</p>}
      {!data && !err && <p className="adm-hint">불러오는 중…</p>}
      {data && (
        <>
          <p className="adm-hint">
            {data.sso_groups_at && `${at(data.sso_groups_at)} 로그인 때 받은 값입니다. `}
            {data.sso_groups == null
              ? 'SSO 응답에 그룹 항목이 오지 않았습니다.'
              : data.sso_groups_count === 0
                ? '그룹 항목은 왔지만 값이 없습니다(0개).'
                : `모두 ${data.sso_groups_count}개입니다.`}
          </p>
          {data.sso_groups_truncated && (
            <p>
              <strong>잘림</strong> —{' '}
              {(data.sso_groups_count ?? 0) > (data.sso_groups?.length ?? 0)
                ? `원래 ${data.sso_groups_count}개 가운데 앞의 ${data.sso_groups?.length}개만 저장했습니다.`
                : '256자를 넘는 값은 뒤를 잘라 저장했습니다.'}
            </p>
          )}
          {data.sso_groups && data.sso_groups.length > 0 && (
            <ul className="adm-ssog">
              {data.sso_groups.map((g, i) => (
                <li key={i}>{g}</li>
              ))}
            </ul>
          )}
        </>
      )}
    </div>
  );
}

/** 그룹 값마다 몇 명이 받았나 — 펼칠 때 불러온다. */
export function SsoGroupTallyPanel() {
  const [open, setOpen] = useState(false);
  const [data, setData] = useState<SsoGroupTally | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [q, setQ] = useState('');
  const [all, setAll] = useState(false);

  const toggle = () => {
    setOpen(!open);
    if (open) return;
    setErr(null);
    fetchSsoGroupTally()
      .then(setData)
      .catch((e: unknown) => setErr(e instanceof Error ? e.message : '불러오기 실패'));
  };

  const hit = (data?.groups ?? []).filter((g) => g.name.toLowerCase().includes(q.trim().toLowerCase()));
  const shown = all ? hit : hit.slice(0, FIRST);

  return (
    <div className="adm-box">
      <div className="adm-actions">
        <strong>SSO 그룹별 인원수</strong>
        <button type="button" className="btn-secondary" aria-expanded={open} onClick={toggle}>
          {open ? '접기' : '보기'}
        </button>
      </div>
      <p className="adm-hint">
        로그인할 때 SSO 가 보낸 그룹을 그대로 보여 줍니다. 확인용이며 <b>포털 권한에는 쓰지 않습니다</b>.
      </p>
      {open && err && <p className="adm-err">⚠ {err}</p>}
      {open && !data && !err && <p className="adm-hint">불러오는 중…</p>}
      {open && data && (
        <>
          <p>
            그룹 {data.groups.length}종 · 기록된 사람 {data.recorded}명(항목이 안 온 사람 {data.missing}명 · 0개로 온 사람{' '}
            {data.empty}명 · 잘린 사람 {data.truncated}명)
          </p>
          {data.truncated > 0 && (
            <p className="adm-hint">잘린 사람의 저장되지 않은 그룹은 세지 못해, 실제 인원은 아래 수보다 많을 수 있습니다.</p>
          )}
          {data.groups.length > 0 && (
            <>
              <div className="adm-filter">
                <label>
                  그룹 찾기 <input type="search" value={q} onChange={(e) => setQ(e.target.value)} />
                </label>
              </div>
              <div className="adm-table-wrap adm-ssog-tally">
                <table className="adm-table">
                  <thead>
                    <tr>
                      <th>그룹</th>
                      <th>받은 사람</th>
                    </tr>
                  </thead>
                  <tbody>
                    {shown.map((g) => (
                      <tr key={g.name}>
                        <td className="adm-ssog-name">{g.name}</td>
                        <td className="adm-nowrap">{g.users}명</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              {hit.length === 0 && <p className="adm-hint">찾는 그룹이 없습니다.</p>}
              {hit.length > shown.length && (
                <button type="button" className="btn-secondary" onClick={() => setAll(true)}>
                  나머지 {hit.length - shown.length}종 더 보기
                </button>
              )}
            </>
          )}
        </>
      )}
    </div>
  );
}
