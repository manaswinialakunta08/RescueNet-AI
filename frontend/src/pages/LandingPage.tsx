import React, { Suspense, lazy, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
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
    detail: 'CWC / IMD Benchmarks · Safety Helplines 1077 & 112',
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
      viewport={{ once: true, amount: 0.22 }}
      transition={{
        duration: 0.72,
        delay: step.delay,
        ease: SAAS_EASE,
      }}
      className={`relative flex w-full ${isRight ? 'md:justify-end' : 'md:justify-start'}`}
    >
      <div
        className={`rn-lift w-full border-l-4 bg-white p-6 shadow-[0_1px_2px_rgba(11,30,59,0.04),0_12px_30px_-20px_rgba(11,30,59,0.16)] sm:p-8 md:w-[82%] lg:w-[68%] ${step.accent} rounded-r-2xl`}
      >
        <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:gap-6">
          <div className="flex shrink-0 items-center gap-3 sm:flex-col sm:items-center sm:gap-2">
            <div
              className={`flex h-12 w-12 items-center justify-center rounded-xl shadow-sm ${step.badgeBg}`}
            >
              <Icon className="h-5 w-5" />
            </div>
            <span className="font-sans text-xs font-semibold uppercase tracking-[0.14em] tabular-nums text-[#0F766E]">
              STEP {step.number}
            </span>
          </div>

          <div className="flex-1">
            <h3 className="font-display text-xl font-bold tracking-tight text-[#0B1E3B]">
              {step.title}
            </h3>
            <p className="mt-2 text-sm leading-relaxed text-slate-600">{step.description}</p>
            <p className="mt-4 inline-flex items-center gap-2 rounded-full border border-slate-200/80 bg-[#F6F8FB] px-3 py-1 text-[11px] font-medium text-slate-600">
              <span className="h-1.5 w-1.5 rounded-full bg-[#0D9488]" aria-hidden="true" />
              {step.detail}
            </p>
          </div>
        </div>
      </div>
    </motion.div>
  );
};

export const LandingPage: React.FC = () => {
  const [staticData, setStaticData] = useState<CachedStaticData | null>(null);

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
    <div className="overflow-x-clip bg-[#F6F8FB] text-[#0F172A]">
      {/* ================================================================ */}
      {/* SECTION 1 – HERO                                                 */}
      {/* ================================================================ */}
      <section className="relative overflow-hidden border-b border-slate-200/80 bg-white">
        <div
          aria-hidden="true"
          className="hero-grid-pattern pointer-events-none absolute inset-0 opacity-60"
        />
        <AmbientOrbs variant="light" />

        <div className="relative mx-auto max-w-6xl px-4 py-14 sm:px-6 sm:py-20 lg:px-8 lg:py-24">
          <div className="grid grid-cols-1 items-center gap-12 lg:grid-cols-12">
            <motion.div
              initial={{ opacity: 0, y: 16 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.45, ease: SAAS_EASE }}
              className="lg:col-span-6"
            >
              <span className="inline-flex items-center gap-2 rounded-full border border-teal-200/90 bg-teal-50/80 px-3.5 py-1 text-xs font-semibold text-[#0F766E]">
                <span className="rn-gentle-pulse h-1.5 w-1.5 rounded-full bg-[#0D9488]" aria-hidden="true" />
                Telangana Flood Monitoring &amp; Environmental Intelligence
              </span>

              <h1 className="mt-5 font-display text-4xl font-bold tracking-[-0.035em] text-[#0B1E3B] sm:text-5xl lg:text-[3.5rem]">
                RescueNet-AI
              </h1>

              <p className="mt-3 font-display text-lg font-medium text-[#0F766E] sm:text-xl">
                Turning Telangana&apos;s hydrological records into clear, localized water insights.
              </p>

              <p className="mt-4 max-w-xl text-sm leading-relaxed text-slate-600 sm:text-base">
                A calm, transparent platform for exploring district rainfall patterns, river water
                levels, historical discharge benchmarks, and past flood records—built so residents,
                planners, and researchers can understand local conditions at a glance.
              </p>

              <div className="mt-8 flex flex-wrap items-center gap-3.5">
                <Link
                  to="/assessment"
                  className="rn-btn group inline-flex items-center gap-2 rounded-xl bg-[#0B1E3B] px-6 py-3 text-sm font-semibold text-white shadow-sm hover:bg-[#0F766E]"
                >
                  Start Flood Assessment
                  <ArrowRight className="h-4 w-4 transition-transform duration-200 group-hover:translate-x-1" />
                </Link>
                <Link
                  to="/dashboard"
                  className="rn-btn inline-flex items-center gap-2 rounded-xl border border-slate-300 bg-white px-6 py-3 text-sm font-semibold text-[#0B1E3B] hover:border-[#0D9488] hover:text-[#0F766E]"
                >
                  View Dashboard
                </Link>
              </div>

              <div className="mt-8 flex flex-wrap items-center gap-x-6 gap-y-2 text-xs text-slate-500">
                <span className="inline-flex items-center gap-1.5">
                  <CheckCircle2 className="h-3.5 w-3.5 text-[#0D9488]" />
                  Verified public datasets
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <CheckCircle2 className="h-3.5 w-3.5 text-[#0D9488]" />
                  Honest, plain-language reporting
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
              <div className="rn-float-slow saas-panel overflow-hidden p-6 sm:p-7">
                <div className="flex items-center justify-between border-b border-slate-100 pb-4">
                  <div>
                    <p className="text-[11px] font-semibold uppercase tracking-wider text-[#0F766E]">
                      Telangana Data Snapshot
                    </p>
                    <h2 className="mt-0.5 font-display text-base font-semibold text-[#0B1E3B]">
                      Seasonal Rainfall Climatology
                    </h2>
                  </div>
                  <span className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-1 text-[11px] font-medium text-slate-600">
                    Historical archive
                  </span>
                </div>

                <div className="mt-5 h-44 w-full">
                  {monthlyClimatology.length > 0 ? (
                    <Suspense
                      fallback={
                        <div className="flex h-full items-center justify-center rounded-lg bg-[#F6F8FB] text-xs text-slate-400">
                          Loading rainfall chart...
                        </div>
                      }
                    >
                      <ClimatologyChart data={monthlyClimatology} />
                    </Suspense>
                  ) : (
                    <div className="flex h-full items-center justify-center rounded-lg bg-[#F6F8FB] px-4 text-center text-xs text-slate-500">
                      Statewide rainfall climatology loads automatically from verified Telangana archives.
                    </div>
                  )}
                </div>

                <div className="mt-5 grid grid-cols-3 gap-3 border-t border-slate-100 pt-5">
                  <div className="rn-lift-sm rounded-lg bg-[#F6F8FB] p-3 transition-all">
                    <div className="flex items-center gap-1.5 text-[11px] font-medium text-slate-500">
                      <CloudRain className="h-3.5 w-3.5 text-[#0D9488]" />
                      <span>Rainfall</span>
                    </div>
                    <p className="mt-1.5 font-sans text-lg font-bold tabular-nums text-[#0B1E3B]">
                      {rainfallCount > 0 ? <CountUpNumber value={rainfallCount} /> : '—'}
                    </p>
                    <p className="text-[11px] text-slate-500">gauges</p>
                  </div>

                  <div className="rn-lift-sm rounded-lg bg-[#F6F8FB] p-3 transition-all">
                    <div className="flex items-center gap-1.5 text-[11px] font-medium text-slate-500">
                      <Waves className="h-3.5 w-3.5 text-[#0F766E]" />
                      <span>River</span>
                    </div>
                    <p className="mt-1.5 font-sans text-lg font-bold tabular-nums text-[#0B1E3B]">
                      {waterLevelCount > 0 ? <CountUpNumber value={waterLevelCount} /> : '—'}
                    </p>
                    <p className="text-[11px] text-slate-500">gauges</p>
                  </div>

                  <div className="rn-lift-sm rounded-lg bg-[#F6F8FB] p-3 transition-all">
                    <div className="flex items-center gap-1.5 text-[11px] font-medium text-slate-500">
                      <Activity className="h-3.5 w-3.5 text-[#0B1E3B]" />
                      <span>Discharge</span>
                    </div>
                    <p className="mt-1.5 font-sans text-lg font-bold tabular-nums text-[#0B1E3B]">
                      {dischargeCount > 0 ? <CountUpNumber value={dischargeCount} /> : '—'}
                    </p>
                    <p className="text-[11px] text-slate-500">archived</p>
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
        className="overflow-hidden border-b border-slate-200/70 bg-white py-8"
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
                      className="shrink-0 border-r border-slate-200/80 px-8 sm:px-12 lg:px-16"
                    >
                      <p
                        className={`font-sans text-2xl font-bold tabular-nums sm:text-3xl ${stat.accent}`}
                      >
                        {stat.value}
                      </p>
                      <p className="mt-1 whitespace-nowrap text-xs font-medium text-slate-500">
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
      {/* SECTION 2 – ABOUT RESCUENET-AI (Clean Editorial Split Layout)    */}
      {/* ================================================================ */}
      <section className="mx-auto max-w-6xl px-4 py-16 sm:px-6 lg:px-8 lg:py-24">
        <div className="grid grid-cols-1 items-start gap-12 lg:grid-cols-12">
          <ScrollReveal className="lg:col-span-7">
            <p className="text-xs font-semibold uppercase tracking-wider text-[#0F766E]">
              About RescueNet-AI
            </p>
            <h2 className="mt-3 font-display text-3xl font-bold tracking-tight text-[#0B1E3B] sm:text-4xl">
              Making Telangana&apos;s flood and water data understandable for everyone
            </h2>
            <p className="mt-5 text-sm leading-relaxed text-slate-600 sm:text-base">
              RescueNet-AI is a regional flood monitoring and environmental intelligence platform
              built specifically for Telangana. During intense monsoon spells across the Godavari
              and Krishna basins, critical hydrological information—rainfall totals, river stage
              heights, discharge archives, and past flood footprints—is often scattered across
              technical portals that are difficult for ordinary residents to read quickly.
            </p>
            <p className="mt-4 text-sm leading-relaxed text-slate-600 sm:text-base">
              Our platform brings those verified public datasets together into one clear workspace.
              By pairing location-based observations with historical context and plain-language
              guidance, RescueNet-AI helps communities understand local water behaviour while
              always staying honest about where archived data ends and official alerts begin.
            </p>
          </ScrollReveal>

          <ScrollReveal delay={0.12} className="lg:col-span-5 lg:pt-8">
            <dl className="divide-y divide-slate-200/90 border-t border-slate-200/90">
              <div className="py-5">
                <dt className="text-xs font-semibold uppercase tracking-wider text-[#0F766E]">
                  Why Telangana
                </dt>
                <dd className="mt-1.5 text-sm leading-relaxed text-slate-700">
                  Seasonal monsoon surges and river-basin inflows periodically affect low-lying
                  mandals, roads, and riverside communities across the state.
                </dd>
              </div>
              <div className="py-5">
                <dt className="text-xs font-semibold uppercase tracking-wider text-[#0F766E]">
                  The Problem Addressed
                </dt>
                <dd className="mt-1.5 text-sm leading-relaxed text-slate-700">
                  Fragmented, highly technical records make it hard to compare local rainfall,
                  nearest river gauges, and past inundation history in one place.
                </dd>
              </div>
              <div className="py-5">
                <dt className="text-xs font-semibold uppercase tracking-wider text-[#0F766E]">
                  Our Guiding Principle
                </dt>
                <dd className="mt-1.5 text-sm leading-relaxed text-slate-700">
                  Observations and forecasts are clearly labelled, and live flood warnings are never
                  fabricated where verified real-time labels are unavailable.
                </dd>
              </div>
            </dl>
          </ScrollReveal>
        </div>
      </section>

      {/* ================================================================ */}
      {/* SECTION 3 – KEY CAPABILITIES (Clean Hairline Feature Matrix)     */}
      {/* ================================================================ */}
      <section className="border-y border-slate-200/80 bg-white">
        <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6 lg:px-8 lg:py-24">
          <ScrollReveal className="max-w-2xl">
            <p className="text-xs font-semibold uppercase tracking-wider text-[#0F766E]">
              Key Capabilities
            </p>
            <h2 className="mt-3 font-display text-3xl font-bold tracking-tight text-[#0B1E3B] sm:text-4xl">
              Comprehensive environmental monitoring in one place
            </h2>
            <p className="mt-3 text-sm leading-relaxed text-slate-600 sm:text-base">
              Six focused capabilities built on verified Telangana records, hydrological baselines,
              and transparent reporting.
            </p>
          </ScrollReveal>

          <div className="mt-12 grid grid-cols-1 gap-x-10 gap-y-10 border-t border-slate-200/80 pt-10 sm:grid-cols-2 lg:grid-cols-3">
            {KEY_CAPABILITIES.map((cap, idx) => {
              const Icon = cap.icon;
              return (
                <ScrollReveal key={cap.title} delay={idx * 0.05} className="group">
                  <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-teal-50 text-[#0F766E] transition-all duration-300 group-hover:-translate-y-0.5 group-hover:bg-[#0B1E3B] group-hover:text-teal-300">
                    <Icon className="h-5 w-5" />
                  </div>
                  <h3 className="mt-4 font-display text-base font-bold text-[#0B1E3B]">
                    {cap.title}
                  </h3>
                  <p className="mt-2 text-sm leading-relaxed text-slate-600">{cap.description}</p>
                </ScrollReveal>
              );
            })}
          </div>
        </div>
      </section>

      {/* ================================================================ */}
      {/* SECTION 4 – HOW IT WORKS (Directional Drop-In Scroll Animations) */}
      {/* ================================================================ */}
      <section className="relative overflow-x-clip bg-[#F6F8FB] py-16 sm:py-20 lg:py-24">
        <div className="mx-auto max-w-5xl px-4 sm:px-6 lg:px-8">
          <ScrollReveal className="mx-auto max-w-2xl text-center">
            <p className="text-xs font-semibold uppercase tracking-wider text-[#0F766E]">
              How It Works
            </p>
            <h2 className="mt-3 font-display text-3xl font-bold tracking-tight text-[#0B1E3B] sm:text-4xl">
              Understand local water conditions in three simple steps
            </h2>
            <p className="mt-3 text-sm leading-relaxed text-slate-600 sm:text-base">
              Built to turn complex environmental datasets into readable, honest summaries anyone can
              follow.
            </p>
          </ScrollReveal>

          {/* Subtle center connector line on desktop */}
          <div className="relative mt-14 space-y-7 sm:space-y-8">
            <div
              aria-hidden="true"
              className="pointer-events-none absolute bottom-6 left-1/2 top-6 hidden w-px -translate-x-1/2 bg-gradient-to-b from-slate-200 via-[#0D9488]/35 to-slate-200 md:block"
            />
            {HOW_IT_WORKS_STEPS.map((step) => (
              <DirectionalStep key={step.number} step={step} />
            ))}
          </div>
        </div>
      </section>

      {/* ================================================================ */}
      {/* SECTION 5 – DATA & TECHNOLOGY (Verified Sources + Architecture)  */}
      {/* ================================================================ */}
      <section className="border-t border-slate-200/80 bg-white">
        <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6 lg:px-8 lg:py-24">
          <ScrollReveal className="max-w-2xl">
            <p className="text-xs font-semibold uppercase tracking-wider text-[#0F766E]">
              Data &amp; Technology
            </p>
            <h2 className="mt-3 font-display text-3xl font-bold tracking-tight text-[#0B1E3B] sm:text-4xl">
              Grounded in verified datasets and honest architecture
            </h2>
            <p className="mt-3 text-sm leading-relaxed text-slate-600 sm:text-base">
              Every metric and chart on RescueNet-AI traces directly to documented public sources
              and evaluated backend services—with zero fabricated predictions.
            </p>
          </ScrollReveal>

          <div className="mt-12 grid grid-cols-1 gap-12 lg:grid-cols-12">
            {/* Verified Datasets List */}
            <ScrollReveal className="lg:col-span-7">
              <div className="flex items-center gap-2 border-b border-slate-200 pb-3">
                <Database className="h-4 w-4 text-[#0D9488]" />
                <h3 className="font-display text-sm font-bold uppercase tracking-wider text-[#0B1E3B]">
                  Verified Data Sources
                </h3>
              </div>

              <ul className="divide-y divide-slate-100">
                {DATA_SOURCES.map((source) => (
                  <li
                    key={source.name}
                    className="flex flex-col justify-between gap-2 py-4 sm:flex-row sm:items-start sm:gap-6"
                  >
                    <div>
                      <p className="font-display text-sm font-semibold text-[#0B1E3B]">
                        {source.name}
                      </p>
                      <p className="mt-1 text-xs leading-relaxed text-slate-600">{source.detail}</p>
                    </div>
                    <span className="shrink-0 self-start rounded-full border border-slate-200 bg-[#F6F8FB] px-2.5 py-0.5 font-sans text-[11px] font-medium tabular-nums text-slate-600">
                      {source.period}
                    </span>
                  </li>
                ))}
              </ul>
            </ScrollReveal>

            {/* Technical Stack & Evaluation Discipline */}
            <ScrollReveal delay={0.12} className="space-y-8 lg:col-span-5">
              <div>
                <div className="flex items-center gap-2 border-b border-slate-200 pb-3">
                  <Server className="h-4 w-4 text-[#0D9488]" />
                  <h3 className="font-display text-sm font-bold uppercase tracking-wider text-[#0B1E3B]">
                    System Architecture
                  </h3>
                </div>
                <dl className="mt-4 space-y-4 text-xs leading-relaxed text-slate-600">
                  <div>
                    <dt className="font-semibold text-[#0B1E3B]">Backend API (FastAPI)</dt>
                    <dd className="mt-0.5">
                      Serves health checks and location-analysis summaries linking verified district
                      boundaries, nearest gauges, NDEM polygons, and official thresholds.
                    </dd>
                  </div>
                  <div>
                    <dt className="font-semibold text-[#0B1E3B]">Machine Learning Pipeline</dt>
                    <dd className="mt-0.5">
                      Evaluates experimental rainfall and water-level models (
                      <span className="font-medium text-slate-800">HistGradientBoosting</span>,{' '}
                      <span className="font-medium text-slate-800">ExtraTrees</span>) against simple
                      persistence baselines before surfacing any forecast.
                    </dd>
                  </div>
                  <div>
                    <dt className="font-semibold text-[#0B1E3B]">Modern Web Frontend</dt>
                    <dd className="mt-0.5">
                      Built with React, TypeScript, Tailwind CSS, Recharts, and Framer Motion with
                      lazy-loaded routes and graceful archived-data fallback when offline.
                    </dd>
                  </div>
                </dl>
              </div>

              <div className="rounded-xl border border-teal-200/80 bg-teal-50/60 p-5">
                <div className="flex items-start gap-3">
                  <FileCheck2 className="mt-0.5 h-5 w-5 shrink-0 text-[#0F766E]" />
                  <div>
                    <p className="font-display text-sm font-semibold text-[#0B1E3B]">
                      Strict Safety Rule
                    </p>
                    <p className="mt-1 text-xs leading-relaxed text-slate-700">
                      Genuine flood-risk classification is intentionally marked{' '}
                      <strong className="font-semibold text-[#0B1E3B]">Unavailable</strong> until
                      dated flood event labels and CWC gauge overlaps exist.
                    </p>
                  </div>
                </div>
              </div>
            </ScrollReveal>
          </div>
        </div>
      </section>

      {/* ================================================================ */}
      {/* SECTION 6 – WHY RESCUENET-AI (Calm Navy Editorial Contrast Band) */}
      {/* ================================================================ */}
      <section className="hero-navy-surface relative overflow-hidden text-white">
        <AmbientOrbs variant="dark" />
        <div className="relative mx-auto max-w-6xl px-4 py-16 sm:px-6 lg:px-8 lg:py-24">
          <ScrollReveal className="max-w-2xl">
            <p className="text-xs font-semibold uppercase tracking-wider text-teal-300">
              Why RescueNet-AI
            </p>
            <h2 className="mt-3 font-display text-3xl font-bold tracking-tight text-white sm:text-4xl">
              Designed for clarity, context, and public trust
            </h2>
            <p className="mt-3 text-sm leading-relaxed text-slate-200 sm:text-base">
              Environmental tools are most useful when they are calm, honest, and simple to read
              under real-world conditions.
            </p>
          </ScrollReveal>

          <div className="mt-12 grid grid-cols-1 gap-x-10 gap-y-8 sm:grid-cols-2 lg:grid-cols-3">
            {WHY_POINTS.map((item, idx) => (
              <ScrollReveal
                key={item.title}
                delay={idx * 0.06}
                className="border-t border-white/20 pt-5"
              >
                <span className="font-sans text-[11px] font-semibold tabular-nums text-teal-300">
                  0{idx + 1}
                </span>
                <h3 className="mt-2 font-display text-lg font-semibold text-white">{item.title}</h3>
                <p className="mt-2 text-sm leading-relaxed text-slate-200/90">
                  {item.description}
                </p>
              </ScrollReveal>
            ))}

            <ScrollReveal
              delay={0.32}
              className="flex flex-col justify-between border-t border-teal-400/50 pt-5"
            >
              <div>
                <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-teal-300">
                  <Layers className="h-3.5 w-3.5" />
                  Explore All Sections
                </span>
                <p className="mt-2 text-sm leading-relaxed text-slate-200/90">
                  Move smoothly between Assessment, Dashboard, and the AI Assistant whenever you
                  need more detail.
                </p>
              </div>
              <Link
                to="/assistant"
                className="group mt-4 inline-flex items-center gap-1.5 text-sm font-semibold text-white transition hover:text-teal-300"
              >
                Ask the AI Assistant
                <ArrowRight className="h-4 w-4 transition-transform duration-200 group-hover:translate-x-1" />
              </Link>
            </ScrollReveal>
          </div>
        </div>
      </section>

      {/* ================================================================ */}
      {/* SECTION 7 – FINAL CALL TO ACTION                                 */}
      {/* ================================================================ */}
      <section className="bg-[#F6F8FB] px-4 py-16 sm:px-6 lg:px-8 lg:py-20">
        <ScrollReveal className="mx-auto max-w-6xl">
          <div className="saas-panel flex flex-col justify-between gap-8 bg-white p-8 sm:p-12 lg:flex-row lg:items-center">
            <div className="max-w-xl">
              <p className="text-xs font-semibold uppercase tracking-wider text-[#0F766E]">
                Get Started
              </p>
              <h2 className="mt-2 font-display text-2xl font-bold tracking-tight text-[#0B1E3B] sm:text-3xl">
                Ready to check available observations for your area?
              </h2>
              <p className="mt-3 text-sm leading-relaxed text-slate-600">
                Choose your Telangana district, mandal, and village to view station records,
                historical context, and official reference levels—or inspect statewide charts on the
                dashboard.
              </p>
              <p className="mt-5 inline-flex items-center gap-2 text-xs font-medium text-slate-500">
                <PhoneCall className="h-3.5 w-3.5 text-[#0D9488]" />
                Emergency helplines: Telangana District Control (1077) · National (112)
              </p>
            </div>

            <div className="flex shrink-0 flex-wrap items-center gap-3">
              <Link
                to="/assessment"
                className="rn-btn group inline-flex items-center gap-2 rounded-xl bg-[#0B1E3B] px-6 py-3 text-sm font-semibold text-white shadow-sm hover:bg-[#0F766E]"
              >
                Open Assessment
                <ArrowRight className="h-4 w-4 transition-transform duration-200 group-hover:translate-x-1" />
              </Link>
              <Link
                to="/dashboard"
                className="rn-btn inline-flex items-center gap-2 rounded-xl border border-slate-300 bg-white px-6 py-3 text-sm font-semibold text-[#0B1E3B] hover:border-[#0D9488] hover:text-[#0F766E]"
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
