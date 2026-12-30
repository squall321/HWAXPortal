// 로컬 C-11 출력만 열고 다른 폴더·주소·변조된 파일을 거절하는지 확인한다.
import { expect, test } from '@playwright/test';
import { createHash } from 'node:crypto';
import { readScene } from '../src/pages/scene/readScene';

const png = new Uint8Array([137, 80, 78, 71, 13, 10, 26, 10]);
const mp4 = new Uint8Array([0, 0, 0, 20, 102, 116, 121, 112]);
const hash = (data: Uint8Array) => createHash('sha256').update(data).digest('hex');
const still = {
  kind: 'still',
  file: 'still_0.500ms.png',
  time_ms: 0.5,
  bytes: png.length,
  sha256: hash(png),
};
const movie = { kind: 'mp4', file: 'render.mp4', bytes: mp4.length, sha256: hash(mp4) };
const result = {
  format: 'sceneforge.render_result',
  version: 1,
  render_id: 'r-1',
  ok: true,
  warnings: ['고정 시점'],
  outputs: [movie, still],
  meta: { deform_label: '변형 ×10' },
};

function local(name: string, bytes: BlobPart, folder = '조립품') {
  return Object.assign(new File([bytes], name), { webkitRelativePath: folder + '/' + name });
}
const manifest = (patch: object = {}) =>
  local('render_result.json', JSON.stringify({ ...result, ...patch }));
const image = local(still.file, png);
const video = local(movie.file, mp4);

test('선택 순서와 무관하게 목록의 MP4와 PNG만 노출한다', async () => {
  const scene = await readScene([image, manifest(), local('other.png', png), video]);
  expect(scene.items.map((i) => i.media.type)).toEqual(['video/mp4', 'image/png']);
  expect(scene.items[1].label).toContain('0.5 ms');
  expect(scene.label).toBe('변형 ×10');
});

test('실패 사유와 알 수 없는 파일 형식을 구분한다', async () => {
  await expect(
    readScene([manifest({ ok: false, reason: '장면 없음', outputs: [] })]),
  ).rejects.toThrow('장면 없음');
  await expect(readScene([manifest({ version: 2 })])).rejects.toThrow('버전 1');
  await expect(readScene([local('render_result.json', '{')])).rejects.toThrow('형식');
  await expect(readScene([image])).rejects.toThrow('찾을 수');
});

test('절대·상대 경로, 외부 주소, 중복과 서로 다른 폴더를 거절한다', async () => {
  for (const file of [
    '../frame.png',
    'sub/frame.png',
    'x\\frame.png',
    'https://example.org/x.png',
    'data:x.png',
    '/frame.png',
  ]) {
    await expect(readScene([manifest({ outputs: [{ ...still, file }] })])).rejects.toThrow('경로');
  }
  await expect(readScene([manifest({ outputs: [still, still] }), image])).rejects.toThrow('중복');
  await expect(readScene([manifest(), video, local(still.file, png, '다른 판')])).rejects.toThrow(
    '폴더',
  );
  await expect(
    readScene([manifest(), video, local(still.file, png, '조립품/하위')]),
  ).rejects.toThrow('폴더');
});

test('누락·형식 불일치·지문 불일치와 파일 크기 초과를 막는다', async () => {
  await expect(readScene([manifest(), video])).rejects.toThrow('파일이 없습니다');
  await expect(readScene([manifest(), video, local(still.file, mp4)])).rejects.toThrow('형식');
  const lone = (patch: object) => manifest({ outputs: [{ ...still, ...patch }] });
  await expect(readScene([lone({ sha256: 'a'.repeat(64) }), image])).rejects.toThrow('SHA-256');
  await expect(readScene([lone({ bytes: 1 }), image])).rejects.toThrow('크기');
  const large = local(still.file, png);
  Object.defineProperty(large, 'size', { value: 129 * 1024 * 1024 });
  await expect(readScene([lone({ bytes: large.size }), large])).rejects.toThrow('128 MiB');
});
