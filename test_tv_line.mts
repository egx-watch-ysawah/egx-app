// TvLine asserted on the markup it produces, WITH A ROW IN IT. The line cannot be seen on a live page tonight:
// tv_close_rows.json carries 0 rows whenever the store is current with the last session, so this test is the only
// evidence the sentence is right. Two cases, the same two TvPriceBlock covers: a read stamp we have, and a read stamp
// we do not have.
//
// Run: npx tsx test_tv_line.mts
import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { TvLine } from './tvclose';

let fails = 0;
const t = (name: string, ok: any, detail?: any) => { if (ok) console.log('PASS ' + name); else { fails++; console.log('FAIL ' + name + (detail !== undefined ? ' :: ' + JSON.stringify(detail).slice(0, 400) : '')); } };

const row = { session_date: '2026-12-31', close: 128.6, prev_close: 127.0, chg_pct: 1.26, volume: 1000, stamp_utc: '2026-12-31T13:05:00Z', status: 'pending_starta', source: 'TradingView' } as any;

// a read twenty minutes old: the sentence must carry 15 + 20, and the stamp beside it
const READ = new Date(Date.now() - 20 * 60000).toISOString();
const cairoHHMM = (iso: string) => new Date(iso).toLocaleTimeString('en-GB', { timeZone: 'Africa/Cairo', hour: '2-digit', minute: '2-digit', hour12: false });

const withStamp = renderToStaticMarkup(React.createElement(TvLine, { tv: row, at: READ }));
const noStamp = renderToStaticMarkup(React.createElement(TvLine, { tv: row }));

// 1. the number is 15 plus our read age, and it is a number rather than a word
const m = withStamp.match(/متأخر حوالي (\d+) دقيقة/);
t('the close line states a delay number', !!m, withStamp);
t('the number is the source fifteen plus our read age', !!m && Math.abs(Number(m[1]) - 35) <= 1, m && m[1]);

// 2. the read stamp is printed beside it, in Cairo time
t('the read stamp is printed beside the number', withStamp.indexOf('قراءة') >= 0 && withStamp.indexOf(cairoHHMM(READ)) >= 0, withStamp);

// 3. the close itself and the words that were already right are untouched
t('the close and its session date still print', withStamp.indexOf('128.60') >= 0 && withStamp.indexOf('31/12') >= 0, withStamp);
t('the not-final volume wording is kept', withStamp.indexOf('وحجمه مش نهائي') >= 0, withStamp);

// 4. THE OLD FORM IS GONE: the delay word with no number, followed straight by the volume note
t('the delay word with no number is gone', !/TradingView، متأخر وحجمه/.test(withStamp) && !/TradingView، متأخر وحجمه/.test(noStamp), withStamp);

// 5. no read stamp, no invented number: the honest sentence, and no read clock
t('a missing read stamp prints the honest sentence', noStamp.indexOf('متأخر 15 دقيقة على الأقل') >= 0, noStamp);
t('a missing read stamp prints no number', !/متأخر حوالي/.test(noStamp), noStamp);
t('a missing read stamp prints no read clock', noStamp.indexOf('قراءة') < 0, noStamp);

console.log('\n' + fails + ' failure(s)');
process.exit(fails ? 1 : 0);
