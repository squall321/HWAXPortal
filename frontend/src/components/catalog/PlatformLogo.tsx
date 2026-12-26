
const stroke = {
  fill: 'none',
  stroke: 'currentColor',
  strokeWidth: 2,
  strokeLinecap: 'round' as const,
  strokeLinejoin: 'round' as const,
};

function Glyph({ id }: { id: string }) {
  switch (id) {
    case 'heax-hub': // hub + spokes (AI agent network)
      return (
        <g {...stroke}>
          <circle cx="28" cy="28" r="4.5" />
          <circle cx="18" cy="18" r="2.5" />
          <circle cx="38" cy="18" r="2.5" />
          <circle cx="18" cy="38" r="2.5" />
          <circle cx="38" cy="38" r="2.5" />
          <path d="M24.7 24.7 20 20M31.3 24.7 36 20M24.7 31.3 20 36M31.3 31.3 36 36" />
        </g>
      );
    case 'ai-data-hub': // stacked database layers
      return (
        <g {...stroke}>
          <ellipse cx="28" cy="19" rx="10" ry="3.6" />
          <path d="M18 19v6c0 2 4.5 3.6 10 3.6S38 27 38 25v-6" />
          <path d="M18 25v6c0 2 4.5 3.6 10 3.6S38 33 38 31v-6" />
        </g>
      );
    case 'mx-white-paper': // document + folded corner
      return (
        <g {...stroke}>
          <path d="M20 16h10l8 8v15a1 1 0 0 1-1 1H20a1 1 0 0 1-1-1V17a1 1 0 0 1 1-1Z" />
          <path d="M30 16v8h8" />
          <path d="M23 30h9M23 35h9" />
        </g>
      );
    case 'report-archive': // bar chart on a baseline
      return (
        <g {...stroke}>
          <path d="M19 39V29M28 39V19M37 39V25" />
          <path d="M16 42h26" />
        </g>
      );
    case 'partmanager': // 파트 과제와 회의 후속 조치
      return (
        <g {...stroke}>
          <rect x="17" y="17" width="22" height="24" rx="3" />
          <path d="m21 24 2 2 3-4M30 24h5m-14 9 2 2 3-4M30 33h5" />
        </g>
      );
    case 'smart-twin-cluster': // twin interlocking hexes
      return (
        <g {...stroke}>
          <path d="M24 15.5l6.5 3.75v7.5L24 30.5l-6.5-3.75v-7.5z" opacity="0.55" />
          <path d="M34 25.5l6.5 3.75v7.5L34 40.5l-6.5-3.75v-7.5z" />
        </g>
      );
    case 'spdm': // lifecycle loop
      return (
        <g {...stroke}>
          <path d="M39 25a12 12 0 1 0 1.5 9" />
          <path d="M40.5 22.5V29h-6.5" />
        </g>
      );
    case 'signalforge': // 퍼지는 신호(VOC 수집)
      return (
        <g {...stroke}>
          <circle cx="21" cy="35" r="2.5" />
          <path d="M21 27a8 8 0 0 1 8 8" />
          <path d="M21 20a15 15 0 0 1 15 15" />
          <path d="M21 13a22 22 0 0 1 22 22" opacity="0.55" />
        </g>
      );
    case 'ste': // 클러스터로 올려 보내는 잡
      return (
        <g {...stroke}>
          <path d="M28 33V17M21.5 23.5 28 17l6.5 6.5" />
          <path d="M17 32v5a2 2 0 0 0 2 2h18a2 2 0 0 0 2-2v-5" />
        </g>
      );
    case 'hwax-risk': // 방패 + 경고
      return (
        <g {...stroke}>
          <path d="M28 14l10 4v8c0 7-4.4 11.6-10 14-5.6-2.4-10-7-10-14v-8z" />
          <path d="M28 21v7M28 33v.5" />
        </g>
      );
    case 'aireadyportal': // AI Ready 데이터(적층) + 반짝임
      return (
        <g {...stroke}>
          <ellipse cx="24" cy="20" rx="8" ry="3" />
          <path d="M16 20v12c0 1.7 3.6 3 8 3s8-1.3 8-3V20" />
          <path d="M16 26c0 1.7 3.6 3 8 3s8-1.3 8-3" opacity="0.55" />
          <path d="M39 27v8M35 31h8" />
        </g>
      );
    case 'odb-hub': // PCB 배선 + 비아
      return (
        <g {...stroke}>
          <path d="M15 21h10l5 5h6" />
          <path d="M15 35h8l5-5h8" />
          <circle cx="39" cy="26" r="2.5" />
          <circle cx="39" cy="30" r="2.5" opacity="0.55" />
        </g>
      );
    case 'knox-bridge': // 두 시스템을 잇는 고리
      return (
        <g {...stroke}>
          <rect x="14" y="24" width="15" height="8" rx="4" />
          <rect x="27" y="24" width="15" height="8" rx="4" />
        </g>
      );
    case 'stepforge': // 등각 상자(STEP 솔리드)
      return (
        <g {...stroke}>
          <path d="M28 15l11 6.3v13.4L28 41l-11-6.3V21.3z" />
          <path d="M17.3 21.5 28 27.7l10.7-6.2M28 27.7V41" />
        </g>
      );
    case 'dynaforge': // 요소망 + 바닥에 떨어지는 방향
      return (
        <g {...stroke}>
          <path d="M18 16h20v13H18zM18 22.5h20M24.7 16v13M31.3 16v13" />
          <path d="M28 33v5M25.5 35.8 28 38.3l2.5-2.5M17 41.5h22" />
        </g>
      );
    case 'packageforge': // 반도체 패키지 — 몸체와 볼
      return (
        <g {...stroke}>
          <path d="M22 17h12v7H22zM16 24h24v7H16z" />
          <circle cx="20" cy="36" r="2" />
          <circle cx="28" cy="36" r="2" />
          <circle cx="36" cy="36" r="2" />
        </g>
      );
    case 'interconnectforge': // 굽은 FPCB 와 양 끝 커넥터
      return (
        <g {...stroke}>
          <rect x="14" y="16" width="8" height="7" rx="1.5" />
          <rect x="34" y="33" width="8" height="7" rx="1.5" />
          <path d="M22 19.5h9a4.5 4.5 0 0 1 0 9h-6a4 4 0 0 0 0 8h9" />
        </g>
      );
    case 'thermalforge': // 방열판 위로 빠지는 열
      return (
        <g {...stroke}>
          <path d="M16 39h24M16 34h24v5H16zM20 34v-5M28 34v-5M36 34v-5" />
          <path d="M22 24c-2-2 2-4 0-7M28 24c-2-2 2-4 0-7M34 24c-2-2 2-4 0-7" opacity="0.7" />
        </g>
      );
    case 'magneticsforge': // 감은 코일
      return (
        <g {...stroke}>
          <rect x="15" y="15" width="26" height="26" rx="8" />
          <rect x="20" y="20" width="16" height="16" rx="5" />
          <rect x="25" y="25" width="6" height="6" rx="2" />
        </g>
      );
    case 'batteryforge': // 배터리 셀
      return (
        <g {...stroke}>
          <path d="M20 19h16a2 2 0 0 1 2 2v18a2 2 0 0 1-2 2H20a2 2 0 0 1-2-2V21a2 2 0 0 1 2-2ZM24 15v4M32 15v4" />
          <path d="M23 26h10M23 31h10M23 36h10" opacity="0.55" />
        </g>
      );
    case 'pcbforge': // 회로 패턴이 놓인 보드
      return (
        <g {...stroke}>
          <rect x="15" y="17" width="26" height="22" rx="2.5" />
          <path d="M19 23h7l4 5h7M19 33h5l3-3" />
          <circle cx="35" cy="22.5" r="1.8" />
          <circle cx="35" cy="34" r="1.8" />
        </g>
      );
    case 'dropforge': // 바닥으로 떨어지는 기기
      return (
        <g {...stroke}>
          <rect x="24" y="15" width="10" height="18" rx="2.5" transform="rotate(28 29 24)" />
          <path d="M16 40h24" />
          <path d="M18 18v7M22 14v5" opacity="0.55" />
        </g>
      );
    case 'computerforge': // 모니터 안의 켜기 표시
      return (
        <g {...stroke}>
          <rect x="14" y="15" width="28" height="19" rx="2.5" />
          <path d="M22 41h12M28 34v7" />
          <path d="M28 19.5v5M24.7 21.5a4.7 4.7 0 1 0 6.6 0" />
        </g>
      );
    case 'siliconforge': // 네 칸으로 나뉜 다이
      return (
        <g {...stroke}>
          <rect x="16" y="16" width="24" height="24" rx="1.5" />
          <path d="M28 16v24M16 26h12M28 31h12" />
          <path d="M20 12v4M28 12v4M36 12v4M20 40v4M28 40v4M36 40v4" opacity="0.55" />
        </g>
      );
    case 'virtualdeviceforge': // 핀이 나온 칩과 자료표의 줄
      return (
        <g {...stroke}>
          <rect x="20" y="14" width="16" height="28" rx="2" />
          <path d="M14 20h6M14 28h6M14 36h6M36 20h6M36 28h6M36 36h6" />
          <path d="M24 22h8M24 28h8M24 34h5" opacity="0.55" />
        </g>
      );
    case 'powerforge': // 전압을 바꾸는 번개
      return (
        <g {...stroke}>
          <path d="M30 14 20 30h8l-2 12 10-16h-8z" />
        </g>
      );
    case 'displayforge': // 화소가 켜진 패널
      return (
        <g {...stroke}>
          <rect x="14" y="16" width="28" height="24" rx="2.5" />
          <path d="M20 22h4v4h-4zM28 22h4v4h-4zM24 30h4v4h-4zM32 30h4v4h-4z" />
        </g>
      );
    case 'cameraforge': // 렌즈
      return (
        <g {...stroke}>
          <path d="M14 20h7l3-4h8l3 4h7v20H14z" />
          <circle cx="28" cy="29" r="6.5" />
          <circle cx="28" cy="29" r="2.2" opacity="0.55" />
        </g>
      );
    case 'actuatorforge': // 앞뒤로 미는 축
      return (
        <g {...stroke}>
          <rect x="14" y="20" width="14" height="16" rx="2" />
          <path d="M28 28h13M37 24l4 4-4 4" />
          <path d="M18 24v8M23 24v8" opacity="0.55" />
        </g>
      );
    case 'speakerforge': // 울리는 진동판
      return (
        <g {...stroke}>
          <path d="M15 24h5l8-7v22l-8-7h-5z" />
          <path d="M33 23.5a7 7 0 0 1 0 9M37 19.5a12.5 12.5 0 0 1 0 17" />
        </g>
      );
    case 'sensorforge': // 재는 눈금
      return (
        <g {...stroke}>
          <path d="M15 36a13 13 0 0 1 26 0z" />
          <path d="M28 36l6-7M28 23v3M18.8 26.8l2.1 2.1M37.2 26.8l-2.1 2.1" />
        </g>
      );
    case 'shieldingforge': // 회로를 덮는 금속 뚜껑
      return (
        <g {...stroke}>
          <path d="M16 36V22l5-4h14l5 4v14M13 36h30" />
          <path d="M22 36v-6h12v6" opacity="0.55" />
          <path d="M16 22h24" />
        </g>
      );
    default:
      return <circle cx="28" cy="28" r="8" {...stroke} />;
  }
}

/** 앱 글리프 타일 — 앱마다 다른 그라디언트(8색) 대신 중립 바탕 + 강조색 선 하나(docs/ui-refresh PLAN §3 타일 색).
 *  색이 분류도 상태도 뜻하지 않아 화면만 소란했다. 글리프 모양이 앱을 가른다. */
export function PlatformLogo({ id, size = 44 }: { id: string; size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 56 56" className="plogo" aria-hidden="true" style={{ color: 'var(--accent-fg)' }}>
      <rect x="1" y="1" width="54" height="54" rx="14" style={{ fill: 'var(--accent-soft)', stroke: 'var(--border)' }} />
      <Glyph id={id} />
    </svg>
  );
}
