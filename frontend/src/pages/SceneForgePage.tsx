// 선택한 SceneForge 결과 폴더의 영상과 정지 화면을 브라우저에서만 보여 준다.
import { useEffect, useRef, useState } from 'react';
import { ErrorBanner } from '../components/common/ErrorBanner';
import { Page, PageHeader } from '../components/ui/Page';
import { readScene, type SceneOutput } from './scene/readScene';
import './scene/viewer.css';

function Preview({ item }: { item: SceneOutput }) {
  const [url, setUrl] = useState('');
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    const local = URL.createObjectURL(item.media);
    setUrl(local);
    return () => URL.revokeObjectURL(local);
  }, [item]);
  if (failed)
    return (
      <ErrorBanner message="이 브라우저에서 파일을 표시할 수 없습니다. 파일의 형식과 코덱을 확인해 주세요." />
    );
  if (!url) return null;
  return (
    <figure>
      {item.media.type === 'video/mp4' ? (
        <video
          controls
          playsInline
          preload="metadata"
          src={url}
          aria-label={item.name}
          onError={() => setFailed(true)}
        />
      ) : (
        <img src={url} alt={item.name} onError={() => setFailed(true)} />
      )}
      <figcaption>
        {item.name} · {item.media.size < 1024 * 1024 ? `${Math.ceil(item.media.size / 1024)} KiB` : `${(item.media.size / 1024 / 1024).toFixed(1)} MiB`}
      </figcaption>
    </figure>
  );
}

export default function SceneForgePage() {
  const input = useRef<HTMLInputElement>(null);
  const [scene, setScene] = useState<Awaited<ReturnType<typeof readScene>>>();
  const [index, setIndex] = useState(0);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  async function open(files: File[]) {
    if (!files.length) return;
    setScene(undefined);
    setIndex(0);
    setError('');
    setBusy(true);
    try {
      setScene(await readScene(files));
    } catch (e) {
      setError(
        e instanceof Error ? e.message : '폴더를 읽을 수 없습니다. 결과 파일을 다시 선택해 주세요.',
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <Page width="wide" className="scene-viewer">
      <PageHeader
        title="SceneForge 렌더 결과"
        desc="이 기기에서만 파일을 확인합니다. 서버로 전송하거나 렌더를 실행하지 않습니다."
        actions={
          <>
            <input
              hidden
              type="file"
              multiple
              {...{ webkitdirectory: '' }}
              ref={input}
              onChange={(e) => {
                void open(Array.from(e.target.files ?? []));
                e.target.value = '';
              }}
            />
            <button
              type="button"
              className="btn-primary"
              disabled={busy}
              onClick={() => input.current?.click()}
            >
              {scene ? '다른 폴더 열기' : '결과 폴더 열기'}
            </button>
          </>
        }
      />
      {error && <ErrorBanner message={error} />}
      {!scene ? (
        <section className="scene-empty" role="status">
          <h2>
            {busy ? '파일 크기와 SHA-256을 대조하고 있습니다.' : 'SceneForge에서 받은 결과 폴더를 선택하세요.'}
          </h2>
          <p>
            <code>render_result.json</code>과 목록에 적힌 MP4 또는 PNG가 같은 폴더에 있어야 합니다.
            zip으로 받았으면 먼저 풀어 주세요.
          </p>
          <p>파일당 128 MiB, 영상과 이미지 합계 512 MiB까지 확인할 수 있습니다.</p>
        </section>
      ) : (
        <>
          <h2>{scene.id}</h2>
          <p>{scene.label} · 보기 전용입니다. 판정에는 원본 해석 결과를 사용하세요.</p>
          {scene.warnings.map((text, i) => (
            <p key={i}>주의 사항 · {text}</p>
          ))}
          <div className="scene-content">
            <nav aria-label="결과 파일">
              {scene.items.map((item, i) => (
                <button
                  key={item.name}
                  type="button"
                  aria-pressed={index === i}
                  onClick={() => setIndex(i)}
                >
                  {item.label}
                  <small>{item.name}</small>
                </button>
              ))}
            </nav>
            <Preview key={index} item={scene.items[index]} />
          </div>
        </>
      )}
    </Page>
  );
}
