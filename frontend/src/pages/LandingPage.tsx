import React, { Suspense, lazy, useEffect, useMemo, useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { motion, useReducedMotion } from 'framer-motion';
import {
  Activity,
  ArrowRight,
  BarChart3,
  Bot,
  CheckCircle2,
  CloudRain,
  Cpu,
  Database,
  FileCheck2,
  Layers,
  MapPin,
  PhoneCall,
  Server,
  ShieldCheck,
  Waves,
} from 'lucide-react';
import {
  AmbientOrbs,
  CountUpNumber,
  SAAS_EASE,
  ScrollReveal,
} from '../components/motion/SaaSMotion';
import { loadVerifiedStaticData, type CachedStaticData } from '../services/locationService';

const ClimatologyChart = lazy(() => import('../components/charts/ClimatologyChart'));

const MONTH_NAMES = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

const COVERAGE_STATS = [
  { value: '33', label: 'Telangana Districts', accent: 'text-[#0B1E3B]' },
  { value: '617', label: 'Mandals Covered', accent: 'text-[#0B1E3B]' },
  { value: '71', label: 'Monitoring Stations', accent: 'text-[#0F766E]' },
  { value: '1,949', label: 'Historical Flood Records', accent: 'text-[#0B1E3B]' },
] as const;

const KEY_CAPABILITIES = [
  {
    icon: CloudRain,
    title: 'Rainfall Monitoring',
    description:
      'Review hourly gauge archives from 38 Telangana stations alongside IMD 0.25° daily district rainfall records.',
  },
  {
    icon: Waves,
    title: 'River Water-Level Monitoring',
    description:
      'Inspect stage observations across 27 telemetry river gauges spanning the Godavari and Krishna basins.',
  },
  {
    icon: Activity,
    title: 'Historical Discharge Analysis',
    description:
      'Reference manual daily river discharge benchmarks recorded between 2003 and 2008 as historical context.',
  },
  {
    icon: MapPin,
    title: 'Location-Based Assessment',
    description:
      'Narrow down from 33 districts to 617 mandals and 11,285 villages to see nearby gauges and reference thresholds.',
  },
  {
    icon: Cpu,
    title: 'Experimental ML Forecasting',
    description:
      'Hydrological regression models (HistGradientBoosting & ExtraTrees) evaluated alongside simple persistence baselines.',
  },
  {
    icon: Bot,
    title: 'AI-Powered Assistance',
    description:
      'Ask everyday questions about local rainfall records, station observations, data limits, and flood safety steps.',
  },
] as const;

const HOW_IT_WORKS_STEPS = [
  {
    number: '01',
    title: 'Choose Your Location',
    description:
      'Select any district, mandal, and village across Telangana from the verified administrative directory to focus your assessment on the area that matters to you.',
    detail: '33 Districts · 617 Mandals · 11,285 Villages',
    icon: MapPin,
    direction: 'left' as const,
    accent: 'border-[#0B1E3B]',
    badgeBg: 'bg-[#0B1E3B] text-white',
    delay: 0.05,
  },
  {
    number: '02',
    title: 'Review Observations',
    description:
      'Examine nearest rainfall gauge readings, river water-level trends, historical discharge records, and past flood inundation footprints with clear date ranges.',
    detail: 'Archived Observations · Historical Context · Trends',
    icon: BarChart3,
    direction: 'right' as const,
    accent: 'border-[#0D9488]',
    badgeBg: 'bg-[#0D9488] text-white',
    delay: 0.2,
  },
  {
    number: '03',
    title: 'Stay Informed & Safe',
    description:
      'Read transparent data limitations, official IMD and CWC reference benchmarks, household preparedness tips, or ask the AI Assistant for plain-language guidance.',
    detail: 'CWC / IMD Benchmarks · Helplines 1077 & 112',
    icon: ShieldCheck,
    direction: 'left' as const,
    accent: 'border-[#0F294A]',
    badgeBg: 'bg-[#0F294A] text-teal-200',
    delay: 0.35,
  },
] as const;

const DATA_SOURCES = [
  {
    name: 'IMD 0.25° Daily Gridded Rainfall',
    period: '2005–2006 & 2018–2025',
    detail: '153 grid cells mapped across all 33 Telangana districts for daily and monthly climatology.',
  },
  {
    name: 'Telangana Hourly Rainfall Telemetry',
    period: '2023–2025',
    detail: '38 automated rain-gauge stations with archived observation series and anomaly notes.',
  },
  {
    name: 'River Water-Level Telemetry',
    period: '2021–2025',
    detail: '26 Godavari Basin sites and Poduttur (Krishna Basin) tracking hourly stage levels in metres.',
  },
  {
    name: 'Manual River Discharge Archive',
    period: '2003–2008',
    detail: 'Historical daily river flow benchmark retained strictly for past context, not live conditions.',
  },
  {
    name: 'NDEM Flood Inundation Composite',
    period: '1998–2022',
    detail: '1,949 verified Telangana polygons (1,025.61 km²) across 17 districts without event dates.',
  },
  {
    name: 'Official IMD & CWC Thresholds',
    period: 'Verified Apr 2025',
    detail: '7 IMD 24-hour rainfall tiers and 9 official CWC main-stem river reference stations.',
  },
] as const;

const WHY_POINTS = [
  {
    title: 'Location-Focused Insights',
    description:
      'Brings regional data down to your specific district, mandal, or village instead of overwhelming you with statewide spreadsheets.',
  },
  {
    title: 'Multiple Verified Sources',
    description:
      'Combines weather-grid archives, station telemetry, historical river flow, and satellite flood footprints in one place.',
  },
  {
    title: 'Historical Context',
    description:
      'Compare seasonal rainfall patterns and past flood-affected areas to understand long-term regional behaviour.',
  },
  {
    title: 'Easy-to-Understand Language',
    description:
      'Clear summaries, clean charts, and an AI Assistant translate hydrological data into readable everyday language.',
  },
  {
    title: 'Transparent Limitations',
    description:
      'Explicitly separates archived data from live alerts—never presenting unverified estimates as official flood warnings.',
  },
] as const;

interface DirectionalStepProps {
  step: (typeof HOW_IT_WORKS_STEPS)[number];
}

const DirectionalStep: React.FC<DirectionalStepProps> = ({ step }) => {
  const prefersReduced = useReducedMotion();
  const Icon = step.icon;
  const isRight = step.direction === 'right';

  const initialProps = prefersReduced
    ? undefined
    : {
        opacity: 0,
        x: isRight ? 68 : -68,
        y: -40,
      };

  const whileInViewProps = prefersReduced
    ? undefined
    : {
        opacity: 1,
        x: 0,
        y: 0,
      };

  return (
    <motion.div
      initial={initialProps}
      whileInView={whileInViewProps}
      viewport={{ once: true, amount: 0.08 }}
      transition={{
        duration: 0.72,
        delay: step.delay,
        ease: SAAS_EASE,
      }}
      className={`relative flex w-full ${isRight ? 'md:justify-end' : 'md:justify-start'}`}
    >
      <div
        className={`rn-lift w-full border-l-4 bg-white p-7 shadow-[0_2px_4px_rgba(11,30,59,0.04),0_14px_34px_-20px_rgba(11,30,59,0.18)] sm:p-9 md:w-[86%] lg:w-[72%] ${step.accent} rounded-r-2xl`}
      >
        <div className="flex flex-col gap-5 sm:flex-row sm:items-start sm:gap-7">
          <div className="flex shrink-0 items-center gap-3.5 sm:flex-col sm:items-center sm:gap-2.5">
            <div
              className={`flex h-14 w-14 items-center justify-center rounded-2xl shadow-sm ${step.badgeBg}`}
            >
              <Icon className="h-6 w-6" />
            </div>
            <span className="font-mono text-[14px] font-bold uppercase tracking-[0.1em] text-[#0F766E]">
              STEP {step.number}
            </span>
          </div>

          <div className="flex-1">
            <h3 className="rn-card-title text-[#0B1E3B]">{step.title}</h3>
            <p className="mt-3 text-[17px] leading-relaxed text-slate-600">{step.description}</p>
            <p className="mt-5 inline-flex items-center gap-2 rounded-full border border-slate-200/90 bg-[#F5F8FC] px-4 py-1.5 font-mono text-[13px] font-semibold text-slate-700">
              <span className="h-2 w-2 rounded-full bg-[#0D9488]" aria-hidden="true" />
              {step.detail}
            </p>
          </div>
        </div>
      </div>
    </motion.div>
  );
};

export const LandingPage: React.FC = () => {
  const { key: locationKey } = useLocation();
  const [staticData, setStaticData] = useState<CachedStaticData | null>(null);
  const [bfcacheEpoch, setBfcacheEpoch] = useState(0);

  // Replay entrance animations cleanly if the browser restores Home from bfcache
  useEffect(() => {
    const onPageShow = (event: PageTransitionEvent) => {
      if (event.persisted) {
        setBfcacheEpoch((prev) => prev + 1);
      }
    };
    window.addEventListener('pageshow', onPageShow);
    return () => window.removeEventListener('pageshow', onPageShow);
  }, []);

  const visitKey = `${locationKey}-${bfcacheEpoch}`;

  useEffect(() => {
    let active = true;
    loadVerifiedStaticData()
      .then((bundle) => {
        if (!active) return;
        setStaticData(bundle);
      })
      .catch(() => {
        // Degrade gracefully if static files fail
      });
    return () => {
      active = false;
    };
  }, []);

  const monthlyClimatology = useMemo(
    () =>
      (staticData?.imdSummary.monthly_summary ?? []).map((m) => ({
        month: MONTH_NAMES[m.month - 1] ?? `M${m.month}`,
        meanMm: Number(m.mean_mm.toFixed(1)),
      })),
    [staticData]
  );

  const rainfallCount = staticData?.stations.rainfall.length ?? 0;
  const waterLevelCount = staticData?.stations.water_level.length ?? 0;
  const dischargeCount = staticData?.stations.discharge.length ?? 0;

  return (
    <div key={visitKey} className="overflow-x-clip bg-[#F5F8FC] text-[#0F172A]">
      {/* ================================================================ */}
      {/* SECTION 1 – HERO                                                 */}
      {/* ================================================================ */}
      <section className="relative overflow-hidden border-b border-slate-200/80 bg-white">
        <div
          aria-hidden="true"
          className="hero-grid-pattern pointer-events-none absolute inset-0 opacity-60"
        />
        <AmbientOrbs variant="light" />

        <div className="relative mx-auto max-w-7xl px-4 py-16 sm:px-6 sm:py-20 lg:px-8 lg:py-24">
          <div className="grid grid-cols-1 items-center gap-12 lg:grid-cols-12">
            <motion.div
              initial={{ opacity: 0, y: 16 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.45, ease: SAAS_EASE }}
              className="lg:col-span-6"
            >
              <span className="rn-eyebrow rounded-full border border-teal-200/90 bg-teal-50/90 px-4 py-2 shadow-sm">
                <span className="rn-gentle-pulse h-2 w-2 rounded-full bg-[#0D9488]" aria-hidden="true" />
                Telangana Hydro-Intelligence
              </span>

              <h1 aria-label="RescueNet-AI" className="rn-hero-title mt-6 text-[#0B1E3B]">
                <span aria-hidden="true">
                  RescueNet
                  <span className="bg-gradient-to-r from-[#0F766E] to-[#0891B2] bg-clip-text text-transparent">
                    -AI
                  </span>
                </span>
              </h1>

              <p className="mt-5 font-display text-[21px] font-semibold leading-snug tracking-[-0.015em] text-[#0F766E] sm:text-[24px]">
                Turning Telangana&apos;s hydrological records into clear, localized water insights.
              </p>

              <p className="rn-body mt-5 max-w-xl text-slate-600">
                A calm, transparent platform for exploring district rainfall patterns, river water
                levels, historical discharge benchmarks, and past flood records—built so residents,
                planners, and researchers can understand local conditions at a glance.
              </p>

              <div className="mt-9 flex flex-wrap items-center gap-4">
                <Link
                  to="/assessment"
                  className="rn-btn group inline-flex items-center gap-2.5 rounded-xl bg-[#0B1E3B] px-7 py-4 text-[17px] font-semibold text-white shadow-md hover:bg-[#0F766E]"
                >
                  Start Flood Assessment
                  <ArrowRight className="h-5 w-5 transition-transform duration-200 group-hover:translate-x-1" />
                </Link>
                <Link
                  to="/dashboard"
                  className="rn-btn inline-flex items-center gap-2 rounded-xl border border-slate-300/90 bg-white px-7 py-4 text-[17px] font-semibold text-[#0B1E3B] shadow-sm hover:border-[#0D9488] hover:text-[#0F766E]"
                >
                  View Dashboard
                </Link>
              </div>

              <div className="mt-8 flex flex-wrap items-center gap-x-7 gap-y-2.5 text-[15px] font-medium text-slate-600">
                <span className="inline-flex items-center gap-2">
                  <CheckCircle2 className="h-5 w-5 text-[#0D9488]" />
                  Verified public datasets
                </span>
                <span className="inline-flex items-center gap-2">
                  <CheckCircle2 className="h-5 w-5 text-[#0D9488]" />
                  Plain-language reporting
                </span>
              </div>
            </motion.div>

            {/* Right Gentle Floating SaaS Data Snapshot Panel */}
            <motion.div
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.52, delay: 0.1, ease: SAAS_EASE }}
              className="lg:col-span-6"
            >
              <div className="rn-float-slow saas-panel overflow-hidden border-slate-200/90">
                <div className="flex flex-wrap items-center justify-between gap-3 bg-[#0B1E3B] px-7 py-5 text-white">
                  <div>
                    <p className="font-mono text-[12.5px] font-semibold uppercase tracking-[0.12em] text-teal-300">
                      Telangana Data Snapshot
                    </p>
                    <h2 className="mt-1 font-display text-[22px] font-bold text-white">
                      Seasonal Rainfall Climatology
                    </h2>
                  </div>
                  <span className="rounded-full border border-white/20 bg-white/10 px-3 py-1 font-mono text-[12px] font-medium text-teal-100">
                    Historical archive
                  </span>
                </div>

                <div className="p-6 sm:p-7">
                  <div className="h-52 w-full">
                    {monthlyClimatology.length > 0 ? (
                      <Suspense
                        fallback={
                          <div className="flex h-full items-center justify-center rounded-xl bg-[#F5F8FC] text-[15px] text-slate-500">
                            Loading rainfall chart...
                          </div>
                        }
                      >
                        <ClimatologyChart data={monthlyClimatology} />
                      </Suspense>
                    ) : (
                      <div className="flex h-full items-center justify-center rounded-xl bg-[#F5F8FC] px-4 text-center text-[15px] text-slate-600">
                        Statewide rainfall climatology loads automatically from verified Telangana archives.
                      </div>
                    )}
                  </div>

                  <div className="mt-6 grid grid-cols-3 gap-3.5 border-t border-slate-100 pt-6">
                    <div className="rn-lift-sm rounded-xl border border-slate-200/80 bg-[#F5F8FC] p-4 transition-all">
                      <div className="flex items-center gap-1.5 text-[14px] font-semibold text-slate-600">
                        <CloudRain className="h-4 w-4 shrink-0 text-[#0D9488]" />
                        <span>Rainfall</span>
                      </div>
                      <p className="mt-2 font-mono text-[28px] font-bold leading-none tabular-nums tracking-tight text-[#0B1E3B] sm:text-[34px]">
                        {rainfallCount > 0 ? <CountUpNumber value={rainfallCount} /> : '—'}
                      </p>
                      <p className="mt-1.5 font-mono text-[12px] font-semibold uppercase tracking-[0.08em] text-slate-500">
                        gauges
                      </p>
                    </div>

                    <div className="rn-lift-sm rounded-xl border border-slate-200/80 bg-[#F5F8FC] p-4 transition-all">
                      <div className="flex items-center gap-1.5 text-[14px] font-semibold text-slate-600">
                        <Waves className="h-4 w-4 shrink-0 text-[#0F766E]" />
                        <span>River</span>
                      </div>
                      <p className="mt-2 font-mono text-[28px] font-bold leading-none tabular-nums tracking-tight text-[#0B1E3B] sm:text-[34px]">
                        {waterLevelCount > 0 ? <CountUpNumber value={waterLevelCount} /> : '—'}
                      </p>
                      <p className="mt-1.5 font-mono text-[12px] font-semibold uppercase tracking-[0.08em] text-slate-500">
                        gauges
                      </p>
                    </div>

                    <div className="rn-lift-sm rounded-xl border border-slate-200/80 bg-[#F5F8FC] p-4 transition-all">
                      <div className="flex items-center gap-1.5 text-[14px] font-semibold text-slate-600">
                        <Activity className="h-4 w-4 shrink-0 text-[#0B1E3B]" />
                        <span>Discharge</span>
                      </div>
                      <p className="mt-2 font-mono text-[28px] font-bold leading-none tabular-nums tracking-tight text-[#0B1E3B] sm:text-[34px]">
                        {dischargeCount > 0 ? <CountUpNumber value={dischargeCount} /> : '—'}
                      </p>
                      <p className="mt-1.5 font-mono text-[12px] font-semibold uppercase tracking-[0.08em] text-slate-500">
                        archived
                      </p>
                    </div>
                  </div>
                </div>
              </div>
            </motion.div>
          </div>
        </div>
      </section>

      {/* Seamless Infinite Statistics Marquee */}
      <section
        aria-label="Telangana coverage statistics"
        className="overflow-hidden border-b border-slate-200/70 bg-white py-10"
      >
        <div className="rn-marquee-viewport">
          <div className="rn-marquee-track">
            {[0, 1, 2, 3].map((copyIdx) => {
              const isClone = copyIdx > 0;
              return (
                <div
                  key={copyIdx}
                  aria-hidden={isClone ? 'true' : undefined}
                  className={`rn-marquee-group ${isClone ? 'rn-marquee-clone' : ''}`}
                >
                  {COVERAGE_STATS.map((stat) => (
                    <div
                      key={`${copyIdx}-${stat.label}`}
                      className="shrink-0 border-r border-slate-200/80 px-10 sm:px-14 lg:px-16"
                    >
                      <p className={`rn-stat-num ${stat.accent}`}>{stat.value}</p>
                      <p className="mt-2 whitespace-nowrap text-[15px] font-semibold text-slate-600">
                        {stat.label}
                      </p>
                    </div>
                  ))}
                </div>
              );
            })}
          </div>
        </div>
      </section>

      {/* ================================================================ */}
      {/* SECTION 2 – ABOUT RESCUENET-AI                                   */}
      {/* ================================================================ */}
      <section className="mx-auto max-w-7xl px-4 py-16 sm:px-6 sm:py-20 lg:px-8 lg:py-24">
        <div className="grid grid-cols-1 items-start gap-14 lg:grid-cols-12">
          <ScrollReveal className="lg:col-span-7">
            <p className="rn-eyebrow">01 · About RescueNet-AI</p>
            <h2 className="rn-section-title mt-4 text-[#0B1E3B]">
              Making Telangana&apos;s flood and water data understandable for everyone
            </h2>
            <p className="rn-body mt-6 text-slate-600">
              RescueNet-AI is a regional flood monitoring and environmental intelligence platform
              built specifically for Telangana. During intense monsoon spells across the Godavari
              and Krishna basins, critical hydrological information—rainfall totals, river stage
              heights, discharge archives, and past flood footprints—is often scattered across
              technical portals that are difficult for ordinary residents to read quickly.
            </p>
            <p className="rn-body mt-5 text-slate-600">
              Our platform brings those verified public datasets together into one clear workspace.
              By pairing location-based observations with historical context and plain-language
              guidance, RescueNet-AI helps communities understand local water behaviour while
              always staying honest about where archived data ends and official alerts begin.
            </p>
          </ScrollReveal>

          <ScrollReveal delay={0.12} className="lg:col-span-5 lg:pt-10">
            <dl className="divide-y divide-slate-200/90 border-t border-slate-200/90">
              <div className="py-6">
                <dt className="font-mono text-[13px] font-bold uppercase tracking-[0.1em] text-[#0F766E]">
                  Why Telangana
                </dt>
                <dd className="mt-2 text-[17px] leading-relaxed text-slate-700">
                  Seasonal monsoon surges and river-basin inflows periodically affect low-lying
                  mandals, roads, and riverside communities across the state.
                </dd>
              </div>
              <div className="py-6">
                <dt className="font-mono text-[13px] font-bold uppercase tracking-[0.1em] text-[#0F766E]">
                  The Problem Addressed
                </dt>
                <dd className="mt-2 text-[17px] leading-relaxed text-slate-700">
                  Fragmented, highly technical records make it hard to compare local rainfall,
                  nearest river gauges, and past inundation history in one place.
                </dd>
              </div>
              <div className="py-6">
                <dt className="font-mono text-[13px] font-bold uppercase tracking-[0.1em] text-[#0F766E]">
                  Our Guiding Principle
                </dt>
                <dd className="mt-2 text-[17px] leading-relaxed text-slate-700">
                  Observations and forecasts are clearly labelled, and live flood warnings are never
                  fabricated where verified real-time labels are unavailable.
                </dd>
              </div>
            </dl>
          </ScrollReveal>
        </div>
      </section>

      {/* ================================================================ */}
      {/* SECTION 3 – KEY CAPABILITIES                                     */}
      {/* ================================================================ */}
      <section className="border-y border-slate-200/80 bg-white">
        <div className="mx-auto max-w-7xl px-4 py-16 sm:px-6 sm:py-20 lg:px-8 lg:py-24">
          <ScrollReveal className="max-w-3xl">
            <p className="rn-eyebrow">02 · Key Capabilities</p>
            <h2 className="rn-section-title mt-4 text-[#0B1E3B]">
              Comprehensive environmental monitoring in one place
            </h2>
            <p className="rn-body mt-4 text-slate-600">
              Six focused capabilities built on verified Telangana records, hydrological baselines,
              and transparent reporting.
            </p>
          </ScrollReveal>

          <div className="mt-14 grid grid-cols-1 gap-x-12 gap-y-12 border-t border-slate-200/80 pt-12 sm:grid-cols-2 lg:grid-cols-3">
            {KEY_CAPABILITIES.map((cap, idx) => {
              const Icon = cap.icon;
              return (
                <ScrollReveal key={cap.title} delay={idx * 0.05} className="group">
                  <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-teal-50 text-[#0F766E] transition-all duration-300 group-hover:-translate-y-0.5 group-hover:bg-[#0B1E3B] group-hover:text-teal-300">
                    <Icon className="h-6 w-6" />
                  </div>
                  <h3 className="rn-card-title mt-5 text-[#0B1E3B]">{cap.title}</h3>
                  <p className="mt-2.5 text-[16.5px] leading-relaxed text-slate-600">
                    {cap.description}
                  </p>
                </ScrollReveal>
              );
            })}
          </div>
        </div>
      </section>

      {/* ================================================================ */}
      {/* SECTION 4 – HOW IT WORKS (Directional Drop-In Scroll Animations) */}
      {/* ================================================================ */}
      <section className="relative overflow-x-clip bg-[#F5F8FC] py-16 sm:py-20 lg:py-24">
        <div className="mx-auto max-w-6xl px-4 sm:px-6 lg:px-8">
          <ScrollReveal className="mx-auto max-w-3xl text-center">
            <p className="rn-eyebrow">03 · How It Works</p>
            <h2 className="rn-section-title mt-4 text-[#0B1E3B]">
              Understand local water conditions in three simple steps
            </h2>
            <p className="rn-body mt-4 text-slate-600">
              Built to turn complex environmental datasets into readable, honest summaries anyone can
              follow.
            </p>
          </ScrollReveal>

          <div className="relative mt-16 space-y-8">
            <div
              aria-hidden="true"
              className="pointer-events-none absolute bottom-6 left-1/2 top-6 hidden w-px -translate-x-1/2 bg-gradient-to-b from-slate-200 via-[#0D9488]/40 to-slate-200 md:block"
            />
            {HOW_IT_WORKS_STEPS.map((step) => (
              <DirectionalStep key={step.number} step={step} />
            ))}
          </div>
        </div>
      </section>

      {/* ================================================================ */}
      {/* SECTION 5 – DATA & TECHNOLOGY                                    */}
      {/* ================================================================ */}
      <section className="border-t border-slate-200/80 bg-white">
        <div className="mx-auto max-w-7xl px-4 py-16 sm:px-6 sm:py-20 lg:px-8 lg:py-24">
          <ScrollReveal className="max-w-3xl">
            <p className="rn-eyebrow">04 · Data &amp; Technology</p>
            <h2 className="rn-section-title mt-4 text-[#0B1E3B]">
              Grounded in verified datasets and honest architecture
            </h2>
            <p className="rn-body mt-4 text-slate-600">
              Every metric and chart on RescueNet-AI traces directly to documented public sources
              and evaluated backend services—with zero fabricated predictions.
            </p>
          </ScrollReveal>

          <div className="mt-14 grid grid-cols-1 gap-14 lg:grid-cols-12">
            <ScrollReveal className="lg:col-span-7">
              <div className="flex items-center gap-2.5 border-b border-slate-200 pb-4">
                <Database className="h-5 w-5 text-[#0D9488]" />
                <h3 className="font-display text-[19px] font-bold uppercase tracking-wide text-[#0B1E3B]">
                  Verified Data Sources
                </h3>
              </div>

              <ul className="divide-y divide-slate-100">
                {DATA_SOURCES.map((source) => (
                  <li
                    key={source.name}
                    className="flex flex-col justify-between gap-3 py-5 sm:flex-row sm:items-start sm:gap-6"
                  >
                    <div>
                      <p className="font-display text-[19px] font-bold text-[#0B1E3B]">
                        {source.name}
                      </p>
                      <p className="mt-1.5 text-[15px] leading-relaxed text-slate-600">
                        {source.detail}
                      </p>
                    </div>
                    <span className="shrink-0 self-start rounded-full border border-slate-200 bg-[#F5F8FC] px-3.5 py-1 font-mono text-[13px] font-semibold tabular-nums text-[#0F766E]">
                      {source.period}
                    </span>
                  </li>
                ))}
              </ul>
            </ScrollReveal>

            <ScrollReveal delay={0.12} className="space-y-8 lg:col-span-5">
              <div>
                <div className="flex items-center gap-2.5 border-b border-slate-200 pb-4">
                  <Server className="h-5 w-5 text-[#0D9488]" />
                  <h3 className="font-display text-[19px] font-bold uppercase tracking-wide text-[#0B1E3B]">
                    System Architecture
                  </h3>
                </div>
                <dl className="mt-5 space-y-5 text-[15.5px] leading-relaxed text-slate-600">
                  <div>
                    <dt className="font-display text-[18px] font-bold text-[#0B1E3B]">
                      Backend API (FastAPI)
                    </dt>
                    <dd className="mt-1">
                      Serves health checks and location-analysis summaries linking verified district
                      boundaries, nearest gauges, NDEM polygons, and official thresholds.
                    </dd>
                  </div>
                  <div>
                    <dt className="font-display text-[18px] font-bold text-[#0B1E3B]">
                      Machine Learning Pipeline
                    </dt>
                    <dd className="mt-1">
                      Evaluates experimental rainfall and water-level models (
                      <span className="font-semibold text-slate-800">HistGradientBoosting</span>,{' '}
                      <span className="font-semibold text-slate-800">ExtraTrees</span>) against simple
                      persistence baselines before surfacing any forecast.
                    </dd>
                  </div>
                  <div>
                    <dt className="font-display text-[18px] font-bold text-[#0B1E3B]">
                      Modern Web Frontend
                    </dt>
                    <dd className="mt-1">
                      Built with React, TypeScript, Tailwind CSS, Recharts, and Framer Motion with
                      lazy-loaded routes and graceful archived-data fallback when offline.
                    </dd>
                  </div>
                </dl>
              </div>

              <div className="rounded-2xl border border-teal-200/80 bg-teal-50/70 p-6">
                <div className="flex items-start gap-3.5">
                  <FileCheck2 className="mt-0.5 h-6 w-6 shrink-0 text-[#0F766E]" />
                  <div>
                    <p className="font-display text-[19px] font-bold text-[#0B1E3B]">
                      Strict Safety Rule
                    </p>
                    <p className="mt-1.5 text-[15px] leading-relaxed text-slate-700">
                      Genuine flood-risk classification is intentionally marked{' '}
                      <strong className="font-bold text-[#0B1E3B]">Unavailable</strong> until dated
                      flood event labels and CWC gauge overlaps exist.
                    </p>
                  </div>
                </div>
              </div>
            </ScrollReveal>
          </div>
        </div>
      </section>

      {/* ================================================================ */}
      {/* SECTION 6 – WHY RESCUENET-AI                                     */}
      {/* ================================================================ */}
      <section className="hero-navy-surface relative overflow-hidden text-white">
        <div
          aria-hidden="true"
          className="hero-grid-dark pointer-events-none absolute inset-0 opacity-70"
        />
        <AmbientOrbs variant="dark" />
        <div className="relative mx-auto max-w-7xl px-4 py-16 sm:px-6 sm:py-20 lg:px-8 lg:py-24">
          <ScrollReveal className="max-w-3xl">
            <p className="rn-eyebrow rn-eyebrow-dark">05 · Why RescueNet-AI</p>
            <h2 className="rn-section-title mt-4 text-white">
              Designed for clarity, context, and public trust
            </h2>
            <p className="rn-body mt-4 text-slate-200">
              Environmental tools are most useful when they are calm, honest, and simple to read
              under real-world conditions.
            </p>
          </ScrollReveal>

          <div className="mt-14 grid grid-cols-1 gap-x-12 gap-y-10 sm:grid-cols-2 lg:grid-cols-3">
            {WHY_POINTS.map((item, idx) => (
              <ScrollReveal
                key={item.title}
                delay={idx * 0.06}
                className="border-t border-white/25 pt-6"
              >
                <span className="font-mono text-[14px] font-bold tabular-nums text-teal-300">
                  0{idx + 1}
                </span>
                <h3 className="rn-card-title mt-2.5 text-white">{item.title}</h3>
                <p className="mt-3 text-[16.5px] leading-relaxed text-slate-200/95">
                  {item.description}
                </p>
              </ScrollReveal>
            ))}

            <ScrollReveal
              delay={0.32}
              className="flex flex-col justify-between border-t border-teal-400/60 pt-6"
            >
              <div>
                <span className="inline-flex items-center gap-2 font-mono text-[13px] font-semibold uppercase tracking-wider text-teal-300">
                  <Layers className="h-4 w-4" />
                  Explore All Sections
                </span>
                <p className="mt-3 text-[16.5px] leading-relaxed text-slate-200/95">
                  Move smoothly between Assessment, Dashboard, and the AI Assistant whenever you
                  need more detail.
                </p>
              </div>
              <Link
                to="/assistant"
                className="group mt-5 inline-flex items-center gap-2 text-[17px] font-semibold text-white transition hover:text-teal-300"
              >
                Ask the AI Assistant
                <ArrowRight className="h-5 w-5 transition-transform duration-200 group-hover:translate-x-1" />
              </Link>
            </ScrollReveal>
          </div>
        </div>
      </section>

      {/* ================================================================ */}
      {/* SECTION 7 – FINAL CALL TO ACTION                                 */}
      {/* ================================================================ */}
      <section className="bg-[#F5F8FC] px-4 py-16 sm:px-6 sm:py-20 lg:px-8 lg:py-20">
        <ScrollReveal className="mx-auto max-w-7xl">
          <div className="saas-panel flex flex-col justify-between gap-8 bg-white p-8 sm:p-12 lg:flex-row lg:items-center">
            <div className="max-w-2xl">
              <p className="rn-eyebrow">Get Started</p>
              <h2 className="rn-section-title mt-3 text-[#0B1E3B]">
                Ready to check available observations for your area?
              </h2>
              <p className="rn-body mt-4 text-slate-600">
                Choose your Telangana district, mandal, and village to view station records,
                historical context, and official reference levels—or inspect statewide charts on the
                dashboard.
              </p>
              <p className="mt-5 inline-flex items-center gap-2.5 text-[15px] font-medium text-slate-600">
                <PhoneCall className="h-5 w-5 text-[#0D9488]" />
                <span>
                  Emergency helplines: District Control{' '}
                  <span className="font-mono font-bold text-[#0B1E3B]">1077</span> · National{' '}
                  <span className="font-mono font-bold text-[#0B1E3B]">112</span>
                </span>
              </p>
            </div>

            <div className="flex shrink-0 flex-wrap items-center gap-4">
              <Link
                to="/assessment"
                className="rn-btn group inline-flex items-center gap-2.5 rounded-xl bg-[#0B1E3B] px-7 py-4 text-[17px] font-semibold text-white shadow-md hover:bg-[#0F766E]"
              >
                Open Assessment
                <ArrowRight className="h-5 w-5 transition-transform duration-200 group-hover:translate-x-1" />
              </Link>
              <Link
                to="/dashboard"
                className="rn-btn inline-flex items-center gap-2 rounded-xl border border-slate-300 bg-white px-7 py-4 text-[17px] font-semibold text-[#0B1E3B] hover:border-[#0D9488] hover:text-[#0F766E]"
              >
                Explore Dashboard
              </Link>
            </div>
          </div>
        </ScrollReveal>
      </section>
    </div>
  );
};
