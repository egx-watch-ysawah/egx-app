import { Signals } from './ui2026/Signals';
import { FairSix } from './ui2026/FairSix';
import React, { useEffect, useState } from 'react';
import { OthersList } from './others';
import { GoldTab, goldOn } from './gold/gold';
import { StocksSubTabs } from './appbar';
import { Navigate } from 'react-router-dom';
import { FileCard, NavLink, Link, Route, Routes, useLocation } from './shim';
import { DATA } from './data';import { V7Card } from './v7';
import { StockChart, Spark, Ring } from './Chart';
import { rows as mkRows, resample, RANGES, TF_AR, TF } from './indic';
import { Ex, X } from './explain';
import { HomeBoard } from './homeboard';
import { IndexList, IdxStock, PageSwitch } from './idx';
import { Use } from './scen_core';
import { TeamBlock, Glossary } from './scen_lazy';
import { tdA, tdW, inSessionNow } from './feed';
import { NewsBlock } from './news';
import { FinVal6 } from './fv6';
import { TopWarn } from './topwarn';
import { AllStocks } from './unavail';


import { Det, Evidence, FinancialStudy, L, PORTFOLIO_KEY, Plan3, Price, RULE_AR, Short, fmt, invalidCandles, num, pc, reason, records, verdict, w20, why } from './shared';
import { MyPosition, Stock } from './screen_stock';
import { About, Info, Market } from './screen_info';
import { HomePanel } from './ui2026/HomePanel';
import { SignalsPage } from './ui2026/HomeSignals';
import { DisclaimerLine } from './ui2026/More';
import { BonyFundamentals, DataAge, HoldingComparison, HoldingContext, PartialHistory, Portfolio, PortfolioVisual, averagePosition, calendarAge, consumeSetupFragment, parsePortfolio, setupMessage } from './screen_portfolio';
// Unknown paths get a plain not-found page. The bare root keeps opening the portfolio screen as before.
function Catch() {
  const loc = useLocation();
  if (loc.pathname === '/' || loc.pathname === '') return <Portfolio/>;
  return <div className="eg-pad" style={{ paddingTop: 54 }}><h2 className="eg-h">الصفحة دي مش موجودة</h2><p className="eg-note">اللينك ده مش معروف عندنا.</p><Link className="eg-back" to="/home">← الرئيسية</Link></div>;
}
export function App() {
    return <FileCard lang="ar" dir="rtl">
        <div className="eg-top"><h1 className="eg-title">أسهمي</h1><span className="eg-live">محفظتي · بيانات يومية</span></div>
        <StocksSubTabs/>
        <Routes>{Object.keys(DATA.stocks).map(k=><Route key={k} path={"/"+k.toLowerCase()} element={<PageSwitch k={k} old={<Stock key={k} k={k}/>}/>}/>)}<Route path="/egx30" element={<IndexList which="egx30"/>}/><Route path="/egx70" element={<IndexList which="egx70"/>}/><Route path="/s/:code" element={<IdxStock/>}/>{goldOn()&&<Route path="/gold" element={<GoldTab/>}/>}<Route path="/others" element={<OthersList/>}/><Route path="/all" element={<AllStocks/>}/><Route path="/o/:code" element={<IdxStock/>}/><Route path="/signals" element={<Signals/>}/><Route path="/spark" element={<SignalsPage/>}/><Route path="/fair" element={<FairSix/>}/><Route path="/home" element={<div className="eg-pad"><HomePanel/><Market/></div>}/><Route path="/" element={<Navigate to="/home" replace/>}/><Route path="/portfolio" element={<Portfolio/>}/><Route path="/more" element={<Info/>}/><Route path="/stocks" element={<Navigate to="/egx30" replace/>}/><Route path="*" element={<Catch/>}/></Routes>
        <DisclaimerLine/>
    </FileCard>;
}
