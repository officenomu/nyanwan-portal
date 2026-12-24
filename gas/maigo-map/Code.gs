/**
 * にゃんわん通信ポータル 迷子さがしマップ API（Google Apps Script）
 *
 * スプレッドシートに紐づけて「ウェブアプリ」として公開する。
 *   実行ユーザー: 自分 / アクセス: 全員
 * 読み取り: GET  ?a=list | ?a=case&id=...&k=...
 * 書き込み: POST（本文は JSON 文字列。Content-Type は text/plain のままでよい）
 *
 * 権限
 *   閲覧（URLを知っている人）: マップを見る・掲示板に書く
 *   協力者（h=協力者キー）  : ピンを追加する
 *   飼い主（k=編集キー）    : 上記すべて＋ピン/投稿の削除・状態変更・情報修正・協力者キーの再発行
 *   管理者（スクリプトプロパティ ADMIN_KEY）: 飼い主と同じことをどのマップにもできる
 */

var SH = { cases: 'マップ', pins: 'ピン', posts: '掲示板' };
var HEAD = {
  cases: ['id', '作成日時', '名前', '種類', '地域', '特徴', 'いなくなった日', '写真', '連絡先', '状態', '編集キー', '協力者キー', '更新日時', '非表示'],
  pins: ['id', 'マップid', '作成日時', '種別', '緯度', '経度', '日時', 'メモ', '書いた人', '公開緯度', '公開経度', '削除'],
  posts: ['id', 'マップid', '作成日時', '名前', '本文', '削除']
};
var PIN_TYPES = ['escape', 'sighting', 'trace', 'trap', 'found'];
var STATUS = ['探しています', '見つかりました', '終了'];
// 高知県のおおよその範囲
var KOCHI = { latMin: 32.70, latMax: 34.00, lngMin: 132.40, lngMax: 134.40 };
var FUZZ_M = 120; // 逃げた場所をずらす最大距離（m）

function ss_() {
  var p = PropertiesService.getScriptProperties(), id = p.getProperty('SHEET_ID');
  if (id) return SpreadsheetApp.openById(id);
  var a = null; try { a = SpreadsheetApp.getActive(); } catch (e) {}
  if (a) return a;
  var n = SpreadsheetApp.create('にゃんわん 迷子さがしマップ データ');
  p.setProperty('SHEET_ID', n.getId());
  return n;
}

function setup() {
  var ss = ss_();
  Object.keys(SH).forEach(function (k) {
    var s = ss.getSheetByName(SH[k]) || ss.insertSheet(SH[k]);
    s.getRange(1, 1, 1, HEAD[k].length).setValues([HEAD[k]]).setFontWeight('bold');
    s.setFrozenRows(1);
    s.getRange(1, 1, s.getMaxRows(), HEAD[k].length).setNumberFormat('@');
  });
  var p = PropertiesService.getScriptProperties();
  if (!p.getProperty('ADMIN_KEY')) p.setProperty('ADMIN_KEY', key_(16));
  var d = ss.getSheetByName('シート1') || ss.getSheetByName('Sheet1'); if (d && ss.getSheets().length > 1) ss.deleteSheet(d);
  return 'ADMIN_KEY: ' + p.getProperty('ADMIN_KEY') + ' / SHEET: ' + ss.getUrl();
}

/* ---------- 入口 ---------- */
function doGet(e) {
  var q = (e && e.parameter) || {};
  try {
    if (q.a === 'list') return out_(listCases_());
    if (q.a === 'case') return out_(getCase_(q.id, q.k || '', q.h || ''));
    return out_({ ok: true, name: 'nyanwan-maigo-map' });
  } catch (err) { return out_({ ok: false, error: String(err.message || err) }); }
}

function doPost(e) {
  var lock = LockService.getScriptLock();
  try {
    var b = JSON.parse((e && e.postData && e.postData.contents) || '{}');
    lock.waitLock(20000);
    var r;
    switch (b.a) {
      case 'create': r = createCase_(b); break;
      case 'pin': r = addPin_(b); break;
      case 'post': r = addPost_(b); break;
      case 'delPin': r = ownerDel_(b, 'pins'); break;
      case 'delPost': r = ownerDel_(b, 'posts'); break;
      case 'update': r = updateCase_(b); break;
      case 'rotate': r = rotate_(b); break;
      case 'orgphoto': r = orgPhoto_(b); break;
      default: throw new Error('不明な操作です');
    }
    return out_(r);
  } catch (err) {
    return out_({ ok: false, error: String(err.message || err) });
  } finally { try { lock.releaseLock(); } catch (x) {} }
}

/* ---------- 読み取り ---------- */
function listCases_() {
  var cases = rows_('cases').filter(function (c) { return !c['非表示'] && c['状態'] !== '終了'; });
  var pins = rows_('pins');
  return {
    ok: true,
    cases: cases.map(function (c) {
      var mine = pins.filter(function (p) { return p['マップid'] === c.id && !p['削除']; });
      var last = mine.reduce(function (m, p) { return p['作成日時'] > m ? p['作成日時'] : m; }, c['更新日時'] || c['作成日時']);
      return pubCase_(c, mine.length, last);
    }).sort(function (a, b) { return a.updated < b.updated ? 1 : -1; })
  };
}

function getCase_(id, k, h) {
  var c = findCase_(id);
  if (!c || c['非表示']) throw new Error('マップが見つかりません');
  var role = roleOf_(c, k, h);
  var owner = role === 'owner';
  var pins = rows_('pins').filter(function (p) { return p['マップid'] === id && !p['削除']; }).map(function (p) {
    var o = { id: p.id, type: p['種別'], when: p['日時'], note: p['メモ'], by: p['書いた人'], created: p['作成日時'] };
    if (p['種別'] === 'escape' && !owner) { o.lat = +p['公開緯度']; o.lng = +p['公開経度']; o.fuzzy = FUZZ_M; }
    else { o.lat = +p['緯度']; o.lng = +p['経度']; }
    return o;
  });
  var posts = rows_('posts').filter(function (p) { return p['マップid'] === id && !p['削除']; }).map(function (p) {
    return { id: p.id, name: p['名前'], text: p['本文'], created: p['作成日時'] };
  });
  var res = { ok: true, role: role, case: pubCase_(c, pins.length, c['更新日時']), pins: pins, posts: posts };
  if (owner) { res.case.helperKey = c['協力者キー']; }
  return res;
}

/* ---------- 書き込み ---------- */
function createCase_(b) {
  var name = clean_(b.name, 30);
  if (!name) throw new Error('名前を入れてください');
  var kind = b.kind === '犬' ? '犬' : (b.kind === '猫' ? '猫' : 'その他');
  // 画面側が決めたIDと編集キーを使う。返事が届かず送り直されても、二重に作らない
  var own = /^[a-hjkmnp-z2-9]{8}$/.test(b.id || '') && /^[a-hjkmnp-z2-9]{12}$/.test(b.editKey || '');
  var id = own ? b.id : key_(8), now = iso_();
  var old = own ? findCase_(id) : null;
  if (old) {
    if (old['編集キー'] !== b.editKey) throw new Error('もう一度「マップを作る」からやり直してください');
    return { ok: true, id: id, editKey: b.editKey, helperKey: old['協力者キー'] };
  }
  var photo = b.photo ? savePhoto_(b.photo, id) : '';
  var editKey = own ? b.editKey : key_(12), helperKey = key_(10);
  sheet_('cases').appendRow([id, now, name, kind, clean_(b.area, 40), clean_(b.feature, 400), clean_(b.lost, 20), photo, clean_(b.contact, 120), STATUS[0], editKey, helperKey, now, '']);
  if (b.lat != null && b.lng != null) {
    // ピンだけ失敗しても、できたマップのリンクは必ず返す（ピンはあとから足せる）
    try { addPinRow_(id, { type: 'escape', lat: b.lat, lng: b.lng, when: b.lost || '', note: 'ここからいなくなりました', by: '飼い主' }); } catch (e) {}
  }
  return { ok: true, id: id, editKey: editKey, helperKey: helperKey };
}

function addPin_(b) {
  var c = findCase_(b.id);
  if (!c) throw new Error('マップが見つかりません');
  var role = roleOf_(c, b.k || '', b.h || '');
  if (role === 'viewer') throw new Error('ピンを立てるには、飼い主さんから届いた協力者リンクが必要です');
  if (c['状態'] === '終了') throw new Error('このマップは終了しています');
  var r = addPinRow_(b.id, b);
  touch_(c);
  return { ok: true, id: r };
}

function addPinRow_(caseId, p) {
  var lat = +p.lat, lng = +p.lng;
  if (!(lat >= KOCHI.latMin && lat <= KOCHI.latMax && lng >= KOCHI.lngMin && lng <= KOCHI.lngMax)) throw new Error('高知県内の場所を選んでください');
  var type = PIN_TYPES.indexOf(p.type) >= 0 ? p.type : 'sighting';
  var pub = type === 'escape' ? fuzz_(lat, lng) : [lat, lng];
  var id = key_(8);
  sheet_('pins').appendRow([id, caseId, iso_(), type, lat, lng, clean_(p.when, 25), clean_(p.note, 300), clean_(p.by, 30), pub[0], pub[1], '']);
  return id;
}

function addPost_(b) {
  var c = findCase_(b.id);
  if (!c || c['非表示']) throw new Error('マップが見つかりません');
  var text = clean_(b.text, 500);
  if (!text) throw new Error('本文を入れてください');
  var cache = CacheService.getScriptCache(), ck = 'post_' + b.id, n = +(cache.get(ck) || 0);
  if (n >= 30) throw new Error('書き込みが多すぎます。少し時間をおいてください');
  cache.put(ck, String(n + 1), 600);
  sheet_('posts').appendRow([key_(8), b.id, iso_(), clean_(b.name, 30) || '匿名', text, '']);
  return { ok: true };
}

function ownerDel_(b, kind) {
  var c = needOwner_(b);
  var s = sheet_(kind), v = s.getDataRange().getValues(), col = HEAD[kind].indexOf('削除');
  for (var i = 1; i < v.length; i++) {
    if (v[i][0] === b.target && v[i][1] === c.id) { s.getRange(i + 1, col + 1).setValue('削除'); touch_(c); return { ok: true }; }
  }
  throw new Error('見つかりません');
}

function updateCase_(b) {
  var c = needOwner_(b);
  var set = {};
  if (b.status && STATUS.indexOf(b.status) >= 0) set['状態'] = b.status;
  ['name:名前:30', 'area:地域:40', 'feature:特徴:400', 'lost:いなくなった日:20', 'contact:連絡先:120'].forEach(function (d) {
    var x = d.split(':'); if (b[x[0]] != null) set[x[1]] = clean_(b[x[0]], +x[2]);
  });
  if (b.photo) set['写真'] = savePhoto_(b.photo, c.id);
  set['更新日時'] = iso_();
  writeCase_(c, set);
  return { ok: true };
}

function rotate_(b) {
  var c = needOwner_(b);
  var nk = key_(10);
  writeCase_(c, { '協力者キー': nk, '更新日時': iso_() });
  return { ok: true, helperKey: nk };
}

/* ---------- ポータル：団体さんの写真アップロード ---------- */
var PORTAL_SHEET = '15rgcqIouB6ahJlT0GWSTSY-EsnnFVBajcsy-uRKOmao'; // 掲載データ（非公開）
function orgPhoto_(b) {
  var org = clean_(b.org, 60), pass = clean_(b.pass, 40);
  if (!org || !pass) throw new Error('団体名と合言葉が必要です');
  var v = SpreadsheetApp.openById(PORTAL_SHEET).getSheetByName('団体').getDataRange().getValues();
  var ok = v.some(function (r, i) { return i > 0 && String(r[0]).trim() === org && String(r[1]).trim() === pass; });
  if (!ok) throw new Error('合言葉が違います');
  var cache = CacheService.getScriptCache(), ck = 'op_' + Utilities.base64EncodeWebSafe(org).slice(0, 40), n = +(cache.get(ck) || 0);
  if (n >= 60) throw new Error('写真が多すぎます。1時間ほどおいてください');
  cache.put(ck, String(n + 1), 3600);
  return { ok: true, url: savePhoto_(b.photo, 'portal', 'PORTAL_FOLDER', 'ポータル 掲載写真') };
}

/* ---------- 補助 ---------- */
function pubCase_(c, nPins, updated) {
  return { id: c.id, name: c['名前'], kind: c['種類'], area: c['地域'], feature: c['特徴'], lost: c['いなくなった日'], photo: c['写真'], contact: c['連絡先'], status: c['状態'], created: c['作成日時'], updated: updated || c['作成日時'], pins: nPins };
}
function roleOf_(c, k, h) {
  var admin = PropertiesService.getScriptProperties().getProperty('ADMIN_KEY');
  if (k && (k === c['編集キー'] || (admin && k === admin))) return 'owner';
  if (h && h === c['協力者キー']) return 'helper';
  return 'viewer';
}
function needOwner_(b) {
  var c = findCase_(b.id);
  if (!c || roleOf_(c, b.k || '', '') !== 'owner') throw new Error('飼い主さん用のリンクから操作してください');
  return c;
}
function touch_(c) { writeCase_(c, { '更新日時': iso_() }); }
function writeCase_(c, set) {
  var s = sheet_('cases');
  Object.keys(set).forEach(function (k) { s.getRange(c._row, HEAD.cases.indexOf(k) + 1).setValue(set[k]); });
}
function findCase_(id) {
  if (!id) return null;
  var r = rows_('cases');
  for (var i = 0; i < r.length; i++) if (r[i].id === id) return r[i];
  return null;
}
function rows_(kind) {
  var v = sheet_(kind).getDataRange().getValues(), h = HEAD[kind], out = [];
  for (var i = 1; i < v.length; i++) {
    if (!v[i][0]) continue;
    var o = { _row: i + 1 };
    for (var j = 0; j < h.length; j++) {
      var x = v[i][j];
      o[j === 0 ? 'id' : h[j]] = x instanceof Date ? Utilities.formatDate(x, 'Asia/Tokyo', "yyyy-MM-dd'T'HH:mm:ss") : x;
    }
    out.push(o);
  }
  return out;
}
function sheet_(kind) {
  var s = ss_().getSheetByName(SH[kind]);
  if (!s) { setup(); s = ss_().getSheetByName(SH[kind]); }
  return s;
}
function savePhoto_(dataUrl, caseId, prop, name) {
  var m = String(dataUrl).match(/^data:(image\/(?:jpeg|png|webp));base64,(.+)$/);
  if (!m) throw new Error('写真の形式が読み取れません');
  var bytes = Utilities.base64Decode(m[2]);
  if (bytes.length > 1500000) throw new Error('写真が大きすぎます');
  var folder = photoFolder_(prop, name);
  var f = folder.createFile(Utilities.newBlob(bytes, m[1], caseId + '_' + Date.now() + '.jpg'));
  f.setSharing(DriveApp.Access.ANYONE_WITH_LINK, DriveApp.Permission.VIEW);
  return 'https://lh3.googleusercontent.com/d/' + f.getId() + '=w900';
}
function photoFolder_(prop, name) {
  prop = prop || 'PHOTO_FOLDER'; name = name || '迷子さがしマップ 写真';
  var p = PropertiesService.getScriptProperties(), id = p.getProperty(prop);
  if (id) { try { return DriveApp.getFolderById(id); } catch (e) {} }
  var f = DriveApp.createFolder(name);
  p.setProperty(prop, f.getId());
  return f;
}
function fuzz_(lat, lng) {
  var d = (40 + Math.random() * (FUZZ_M - 40)), t = Math.random() * 2 * Math.PI;
  var dLat = d * Math.cos(t) / 111320, dLng = d * Math.sin(t) / (111320 * Math.cos(lat * Math.PI / 180));
  return [Math.round((lat + dLat) * 1e5) / 1e5, Math.round((lng + dLng) * 1e5) / 1e5];
}
function clean_(s, n) { return String(s == null ? '' : s).replace(/[\u0000-\u0008\u000b\u000c\u000e-\u001f]/g, '').trim().slice(0, n); }
function key_(n) {
  var a = 'abcdefghjkmnpqrstuvwxyz23456789', s = '';
  for (var i = 0; i < n; i++) s += a.charAt(Math.floor(Math.random() * a.length));
  return s;
}
function iso_() { return Utilities.formatDate(new Date(), 'Asia/Tokyo', "yyyy-MM-dd'T'HH:mm:ss"); }
function out_(o) { return ContentService.createTextOutput(JSON.stringify(o)).setMimeType(ContentService.MimeType.JSON); }
