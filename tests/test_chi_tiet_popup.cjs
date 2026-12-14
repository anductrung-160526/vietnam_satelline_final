// node tests/test_chi_tiet_popup.cjs
// Bảng chi tiết mở ngay trên màn ảnh đêm: dựng trang thật trong trình duyệt, chặn mọi
// lời gọi /api/ bằng dữ liệu giả để kiểm tra riêng phần giao diện, không cần database.
const assert = require('node:assert/strict');
const http = require('node:http');
const fs = require('node:fs');
const path = require('node:path');
const {chromium} = require('playwright');

const root = path.resolve(__dirname, '..');
const TYPES = {'.html':'text/html', '.js':'text/javascript', '.css':'text/css'};

const PROVINCE = {
  province: {province_code:'01', province_name:'Hà Nội'},
  year: 2024, month: 0, source: 'VIIRS', unit: 'nW/cm²/sr',
  fields: [
    {field:'avg_rad', name:'Bức xạ đầu vào', stage:'Raw', value:null, unit:'nW/cm²/sr',
     is_raster:true, band:1, available:false, reason:'Chưa đăng ký ảnh gốc.'},
    {field:'grdp_so_sanh', name:'GRDP giá so sánh', stage:'Raw', value:1234.5, unit:'tỷ đồng', reason:''},
    {field:'grdp_hien_hanh', name:'GRDP giá hiện hành', stage:'Raw', value:null, unit:'tỷ đồng',
     reason:'Chưa có GRDP ở cơ sở giá/năm này.'},
    {field:'sol', name:'Tổng sáng sau loại nền', stage:'Processed', value:78335, unit:'nW/cm²/sr', reason:''},
    {field:'lit_area_km2', name:'Diện tích sáng', stage:'Processed', value:3485.07, unit:'km²', reason:''},
    {field:'light_gdp_elasticity', name:'Tỷ số tăng trưởng ánh sáng/GRDP', stage:'Processed',
     value:0.87, unit:'không thứ nguyên', reason:''},
  ],
  raw_asset:null, processed_asset:null, class_asset:null, classes:[], class_summary:null,
  is_simulated:false, tiles:null, class_status:'missing',
  class_reason:'Chưa có kết quả năm mức sáng và ngưỡng đã cấu hình cho tỉnh/mốc này.',
};

const API = {
  '/api/health': {ok:true, so_tinh:63},
  '/api/provinces': {tinh:[{province_code:'01', province_name:'Hà Nội'},
                           {province_code:'79', province_name:'TP. Hồ Chí Minh'}]},
  '/api/indicators': {chi_so:[]},
  '/api/panel': {chi_so:[], dong:[], canh_bao:[]},
  '/api/basemap': {tiles:null, co_san:{nam:true, thang:false}, chi_tiet:[{year:2024, month:0}]},
  '/api/boundaries.geojson': {type:'FeatureCollection', features:[{type:'Feature',
    properties:{province_code:'01', province_name:'Hà Nội'},
    geometry:{type:'Polygon', coordinates:[[[105.3,20.6],[106.0,20.6],[106.0,21.4],[105.3,21.4],[105.3,20.6]]]}}]},
  '/api/demo/province': PROVINCE,
  // Cửa sổ "kinh tế đêm" đọc đúng API của màn Chỉ số kinh tế đêm, không đọc số lưu sẵn.
  '/api/demo/economy': {
    snapshot_id:'test-snapshot',
    columns:[
      {field:'grdp_so_sanh', name:'GRDP theo giá so sánh', stage:'Raw', unit:'tỷ đồng, giá 2010'},
      {field:'grdp_hien_hanh', name:'GRDP theo giá hiện hành', stage:'Raw', unit:'tỷ đồng, giá từng năm'},
      {field:'sol', name:'Tổng ánh sáng đêm (SOL)', stage:'Processed', unit:'U'},
      {field:'light_gdp_elasticity', name:'Tỷ số tăng trưởng ánh sáng–GRDP', stage:'Processed', unit:'không thứ nguyên'},
      {field:'predicted_gdp', name:'GRDP ước lượng từ ánh sáng', stage:'Processed', unit:'tỷ đồng'},
      {field:'l_res_road', name:'Ánh sáng nhà ở và đường (L_res + L_road)', stage:'Processed', unit:'U'},
      {field:'l_ne', name:'Ánh sáng kinh tế đêm (L_NE)', stage:'Processed', unit:'U'},
      {field:'nei_pct', name:'Chỉ số kinh tế đêm (NEI)', stage:'Processed', unit:'%'},
      {field:'sol_ma3', name:'Tổng ánh sáng đêm trung bình ba tháng lịch', stage:'Processed', unit:'U'},
    ],
    dong:[{province_code:'01', province_name:'Hà Nội', year:2024, month:0, grdp_so_sanh:1234.5,
           grdp_hien_hanh:null, sol:78335, light_gdp_elasticity:0.55, predicted_gdp:999,
           l_res_road:51234.25, l_ne:4321.5, nei_pct:5.52, sol_ma3:null}],
    hoi_quy:{}, regression_rows:[], paired_count:0,
  },
};

const server = http.createServer((request, response) => {
  const name = request.url.split('?')[0];
  const file = path.join(root, 'frontend', name === '/' ? 'index.html' : name);
  if(!file.startsWith(path.join(root, 'frontend')) || !fs.existsSync(file)){
    response.writeHead(404); response.end('not found'); return;
  }
  response.writeHead(200, {'Content-Type': TYPES[path.extname(file)] || 'application/octet-stream'});
  response.end(fs.readFileSync(file));
});

(async () => {
  await new Promise(ok => server.listen(0, '127.0.0.1', ok));
  const base = `http://127.0.0.1:${server.address().port}`;
  const browser = await chromium.launch();
  const page = await browser.newPage();
  const loi = [];
  page.on('pageerror', e => loi.push(e.message));
  await page.route('**/api/**', route => {
    const name = new URL(route.request().url()).pathname;
    if(!(name in API)) return route.fulfill({status:404, body:'{}'});
    route.fulfill({status:200, contentType:'application/json',
                   headers:{'X-Snapshot-ID':'test-snapshot'},
                   body:JSON.stringify(API[name])});
  });
  try{
    await page.goto(base, {waitUntil:'networkidle'});
    const o = page.locator('#o-chi-tiet');
    const nutDem = page.locator('[data-chitiet="dem"]');
    const nutKinhTe = page.locator('[data-chitiet="kinhte"]');

    // Mặc định là chế độ xem ảnh: không có bảng nào che bản đồ.
    await assert.rejects(o.waitFor({state:'visible', timeout:400}));
    assert.equal(await nutDem.getAttribute('aria-expanded'), 'false');

    // Mặc định chưa chọn gì: không đọc số tỉnh, không có mốc, bảng màn 2 trống.
    assert.equal(await page.locator('#context-year').inputValue(), '');
    assert.equal(await page.locator('#chon-nam').inputValue(), '');
    assert.match(await page.locator('#context-summary').innerText(), /Chọn tỉnh và năm/);
    assert.match(await page.locator('#canh-bao-bang').innerText(), /Chọn tỉnh, chỉ số và mốc thời gian/);
    assert.equal(await page.locator('#ds-chiso input:checked').count(), 0);
    assert.equal(await page.locator('#ds-tinh input:checked').count(), 0);
    await page.locator('#context-province').selectOption('01');
    await page.locator('#context-year').selectOption('2024');
    await page.waitForFunction(() => document.getElementById('context-summary').textContent.includes('Hà Nội · 2024'));

    // Nút chỉ số đêm: chỉ số ánh sáng, KHÔNG lẫn GRDP sang đây.
    await nutDem.click();
    await o.waitFor({state:'visible'});
    assert.equal(await nutDem.getAttribute('aria-expanded'), 'true');
    let chu = await page.locator('#chi-tiet-than').innerText();
    assert.match(chu, /Tổng sáng sau loại nền/);
    assert.match(chu, /78\.335/);                       // số định dạng theo vi-VN
    assert.match(chu, /Diện tích sáng/);
    assert.ok(!/GRDP/.test(chu), 'Bảng chỉ số đêm không được chứa GRDP.');
    assert.ok(!/Bức xạ đầu vào/.test(chu), 'Băng ảnh Raw không phải một con số của mốc.');
    assert.match(await page.locator('#chi-tiet-than .pham-vi').innerText(), /Hà Nội · 2024 · nguồn VIIRS/);

    // Đổi sang nút kia: cùng một cửa sổ, đổi nội dung, không mở thêm cửa sổ thứ hai.
    await nutKinhTe.click();
    await page.waitForFunction(() => document.getElementById('chi-tiet-ten').textContent.includes('kinh tế'));
    assert.equal(await nutDem.getAttribute('aria-expanded'), 'false');
    assert.equal(await nutKinhTe.getAttribute('aria-expanded'), 'true');
    chu = await page.locator('#chi-tiet-than').innerText();
    await page.waitForFunction(() => document.getElementById('chi-tiet-than').innerText.includes('NEI'));
    chu = await page.locator('#chi-tiet-than').innerText();
    assert.match(chu, /GRDP theo giá so sánh/);
    assert.match(chu, /1\.234,50/);
    // Đủ các chỉ số kinh tế đêm như màn Chỉ số kinh tế đêm, lấy số đang tính chứ không lấy số lưu cũ.
    assert.match(chu, /Ánh sáng kinh tế đêm \(L_NE\)/);
    assert.match(chu, /4\.321,50/);
    assert.match(chu, /Ánh sáng nhà ở và đường/);
    assert.match(chu, /Chỉ số kinh tế đêm \(NEI\)/);
    assert.match(chu, /5,52/);
    assert.match(chu, /Tỷ số tăng trưởng ánh sáng–GRDP/);
    assert.match(chu, /0,55/);
    assert.ok(!/0,87/.test(chu), 'Không được dùng số kinh tế lưu sẵn của /api/demo/province.');
    assert.ok(!/GRDP ước lượng/.test(chu), 'GRDP ước lượng ẩn như ở màn kinh tế.');
    assert.ok(!/trung bình ba tháng/.test(chu), 'Dòng năm không hiện chỉ số chỉ có theo tháng.');
    assert.match(chu, /nW\/cm²\/sr/);
    // Thiếu số thì nói rõ là thiếu, không bịa và không để trống.
    assert.match(chu, /Chưa có GRDP ở cơ sở giá\/năm này/);

    // Nhấn lại chính nút đang mở thì ẩn đi, trả màn hình về chế độ xem ảnh.
    await nutKinhTe.click();
    await o.waitFor({state:'hidden'});
    assert.equal(await nutKinhTe.getAttribute('aria-expanded'), 'false');

    // Nút ✕ và phím Esc cũng phải đóng được.
    await nutDem.click();
    await o.waitFor({state:'visible'});
    await page.locator('#dong-chi-tiet').click();
    await o.waitFor({state:'hidden'});
    await nutDem.click();
    await o.waitFor({state:'visible'});
    await page.keyboard.press('Escape');
    await o.waitFor({state:'hidden'});

    // Chuyển sang toàn quốc khi bảng đang mở: nói rõ phải chọn tỉnh, không giữ số cũ.
    await nutDem.click();
    await o.waitFor({state:'visible'});
    await page.locator('#nut-toan-quoc').click();
    await page.waitForFunction(() =>
      document.getElementById('chi-tiet-than').innerText.includes('Chọn một tỉnh'));
    chu = await page.locator('#chi-tiet-than').innerText();
    assert.ok(!/78\.335/.test(chu), 'Không được giữ số của tỉnh cũ sau khi đổi phạm vi.');

    assert.deepEqual(loi, [], 'Trang không được ném lỗi JavaScript.');
    console.log('Bảng chi tiết trên màn ảnh đêm: mở, đổi nhóm, ẩn và đổi ngữ cảnh đều đạt.');
  } finally {
    await browser.close();
    server.close();
  }
})();
