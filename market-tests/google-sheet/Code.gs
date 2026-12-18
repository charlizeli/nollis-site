/**
 * nollis market tests: saves answers from the published test pages into this
 * spreadsheet. One row per tester. The row is updated when they change their
 * answer or add a comment, so nobody is counted twice.
 *
 * Run setup() once, then deploy as a web app (see README.md).
 */
var SHEET = 'Responses';
var SUMMARY = 'Summary';
var WAITLIST = 'Waitlist';
var WAITLIST_HEADERS = ['Signed up', 'Email', 'First name', 'Product page'];
var EMAIL_RE = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;
var PRODUCTS = { 'scalp-balance': 'Scalp balance', 'conditioner': 'Conditioner' };
var HEADERS = ['ID', 'Product', 'First answered', 'Last updated', 'Answer', 'Finished', 'Comment'];
var MAX_COMMENT = 500;

function setup() {
  var ss = SpreadsheetApp.getActiveSpreadsheet();
  var sheet = ss.getSheetByName(SHEET) || ss.insertSheet(SHEET);
  sheet.getRange(1, 1, 1, HEADERS.length).setValues([HEADERS]).setFontWeight('bold');
  sheet.setFrozenRows(1);
  // plain text, so an id like 1e5 is not read as a number and a comment that
  // starts with = is not run as a formula
  sheet.getRange('A:B').setNumberFormat('@');
  sheet.getRange('E:G').setNumberFormat('@');
  sheet.getRange('C:D').setNumberFormat('yyyy-mm-dd hh:mm');
  sheet.setColumnWidth(1, 150);
  sheet.setColumnWidth(3, 130);
  sheet.setColumnWidth(4, 130);
  sheet.setColumnWidth(7, 420);

  waitlistSheet(ss);

  var sum = ss.getSheetByName(SUMMARY) || ss.insertSheet(SUMMARY);
  sum.clear();
  sum.getRange(1, 1, 1, 5)
    .setValues([['Product', 'Responses', 'Would buy', 'Would not buy', 'With a comment']])
    .setFontWeight('bold');
  var names = Object.keys(PRODUCTS).map(function (k) { return PRODUCTS[k]; });
  names.forEach(function (name, i) {
    var r = i + 2;
    sum.getRange(r, 1).setValue(name);
    sum.getRange(r, 2, 1, 4).setFormulas([[
      '=COUNTIF(Responses!B:B,A' + r + ')',
      '=COUNTIFS(Responses!B:B,A' + r + ',Responses!E:E,"Would buy")',
      '=COUNTIFS(Responses!B:B,A' + r + ',Responses!E:E,"Would not buy")',
      '=COUNTIFS(Responses!B:B,A' + r + ',Responses!G:G,"?*")'
    ]]);
  });
  var total = names.length + 2;
  sum.getRange(total, 1).setValue('All products');
  sum.getRange(total, 2, 1, 4).setFormulas([[
    '=SUM(B2:B' + (total - 1) + ')',
    '=SUM(C2:C' + (total - 1) + ')',
    '=SUM(D2:D' + (total - 1) + ')',
    '=SUM(E2:E' + (total - 1) + ')'
  ]]);
  sum.getRange(total, 1, 1, 5).setFontWeight('bold');
  sum.setColumnWidths(1, 5, 140);
}

// The waitlist is kept on its own tab, apart from the answers, so feedback
// stays anonymous. Created on first use if setup() was run before it existed.
function waitlistSheet(ss) {
  var sheet = ss.getSheetByName(WAITLIST);
  if (!sheet) {
    sheet = ss.insertSheet(WAITLIST);
    sheet.getRange(1, 1, 1, WAITLIST_HEADERS.length).setValues([WAITLIST_HEADERS]).setFontWeight('bold');
    sheet.setFrozenRows(1);
    sheet.getRange('B:D').setNumberFormat('@');
    sheet.getRange('A:A').setNumberFormat('yyyy-mm-dd hh:mm');
    sheet.setColumnWidth(1, 130);
    sheet.setColumnWidth(2, 260);
    sheet.setColumnWidth(3, 160);
    sheet.setColumnWidth(4, 130);
  }
  return sheet;
}

function doGet() {
  return ContentService.createTextOutput('nollis feedback endpoint is running');
}

function doPost(e) {
  var lock = LockService.getScriptLock();
  lock.waitLock(10000);
  try {
    var data = JSON.parse(e.postData.contents);
    if (data.type === 'waitlist') return addToWaitlist(data);
    var product = PRODUCTS[data.page];
    var answer = data.choice === 'yes' ? 'Would buy' : data.choice === 'no' ? 'Would not buy' : null;
    var id = String(data.id || '');
    var sheet = SpreadsheetApp.getActiveSpreadsheet().getSheetByName(SHEET);
    if (!sheet || !product || !answer || !/^[0-9a-f]{16}$/.test(id)) {
      return reply({ ok: false });
    }
    var comment = String(data.comment || '').trim().slice(0, MAX_COMMENT);
    var finished = data.sent === true;
    var now = new Date();

    var hit = sheet.getRange('A:A').createTextFinder(id).matchEntireCell(true).findNext();
    if (hit) {
      var row = hit.getRow();
      var old = sheet.getRange(row, 1, 1, HEADERS.length).getValues()[0];
      sheet.getRange(row, 2, 1, 6).setValues([[
        product, old[2], now, answer, (finished || old[5] === 'Yes') ? 'Yes' : 'No', comment
      ]]);
    } else {
      sheet.appendRow([id, product, now, now, answer, finished ? 'Yes' : 'No', comment]);
    }
    return reply({ ok: true });
  } catch (err) {
    return reply({ ok: false });
  } finally {
    lock.releaseLock();
  }
}

function addToWaitlist(data) {
  var product = PRODUCTS[data.page];
  var email = String(data.email || '').trim();
  var name = String(data.name || '').trim().slice(0, 60);
  if (!product || email.length > 254 || !EMAIL_RE.test(email)) return reply({ ok: false });
  var sheet = waitlistSheet(SpreadsheetApp.getActiveSpreadsheet());
  // one row per address: a repeat only fills in a missing first name
  var hit = sheet.getRange('B:B').createTextFinder(email).matchEntireCell(true).matchCase(false).findNext();
  if (hit) {
    if (name) sheet.getRange(hit.getRow(), 3).setValue(name);
  } else {
    sheet.appendRow([new Date(), email, name, product]);
  }
  return reply({ ok: true });
}

function reply(obj) {
  return ContentService.createTextOutput(JSON.stringify(obj)).setMimeType(ContentService.MimeType.JSON);
}
