import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { motion, useMotionValueEvent, useReducedMotion, useScroll, useTransform } from 'framer-motion';
import {
  Activity,
  ArrowRight,
  BarChart3,
  Bot,
  ChevronDown,
  CloudRain,
  Compass,
  Database,
  Layers,
  LayoutDashboard,
  MapPin,
  MapPinned,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  Waves,
} from 'lucide-react';
import { HomeTelangana3D } from '../components/landing/HomeTelangana3D';
import { FloatingAtmosphere } from '../components/motion/FloatingAtmosphere';
import { SpatialCard, SpatialFloat } from '../components/motion/SpatialSurface';
import {
  getButtonLiftProps,
  getDirectionalFallVariants,
  pageRevealVariants,
  reducedMotionFadeVariants,
  scrollFallVariants,
  scrollStaggerVariants,
} from '../components/motion/spatialMotionPresets';
import { useRescueNet } from '../context/RescueNetContext';
import { loadVerifiedStaticData, resolveSelectedLocation } from '../services/locationService';

const ABOUT_PANELS = [
  {
    eyebrow: 'Community Preparedness',
    title: 'Local Flood Awareness',
    icon: ShieldCheck,
    description:
      'Flooding can affect communities, infrastructure, agriculture and everyday life. Understanding environmental conditions at a local level is an important step towards better awareness and preparedness.',
  },
  {
    eyebrow: 'Telangana Focus',
    title: 'Integrated Analysis',
    icon: Database,
    description:
      'RescueNet-AI brings together environmental datasets and machine-learning-based analysis to provide location-specific flood-risk insights for Telangana.',
  },
  {
    eyebrow: 'Administrative Precision',
    title: 'District to Village',
    icon: MapPinned,
    description:
      'Users can select their district, mandal and village or place to explore the available information and understand the flood-risk assessment for that location.',
  },
  {
    eyebrow: 'Multi-Source Context',
    title: 'Combined Hydrology Data',
    icon: Layers,
    description:
      'The platform combines multiple environmental data sources, including rainfall, water levels and river discharge, to support a more comprehensive understanding of flood-related conditions.',
  },
];

const WHY_RESCUENET_CARDS = [
  {
    title: 'Location-Based Assessment',
    icon: MapPin,
    description:
      'Explore flood-risk information based on your selected district, mandal and village or place.',
  },
  {
    title: 'Environmental Data Analysis',
    icon: BarChart3,
    description:
      'Understand rainfall, water-level and river-discharge information through visualizations and monitoring sections.',
  },
  {
    title: 'Data-Driven Insights',
    icon: Sparkles,
    description:
      "Explore flood-risk assessments generated using the platform's available datasets and trained machine-learning models.",
  },
];

const HOW_TO_USE_STEPS = [
  {
    step: 'Step 01',
    title: 'Select Your Location',
    direction: 'left' as const,
    icon: MapPin,
    description:
      'Choose your district, mandal and village or place to identify the area you want to explore.',
  },
  {
    step: 'Step 02',
    title: 'Explore Flood Risk',
    direction: 'right' as const,
    icon: ShieldAlert,
    description:
      'View the flood-risk assessment for your selected location and understand the available environmental information.',
  },
  {
    step: 'Step 03',
    title: 'Monitor Environmental Data',
    direction: 'left' as const,
    icon: Activity,
    description:
      'Explore rainfall, water-level and river-discharge information through clear charts and visualizations.',
  },
  {
    step: 'Step 04',
    title: 'Ask the AI Assistant',
    direction: 'right' as const,
    icon: Bot,
    description:
      'Interact with the AI assistant to ask questions about flood risks, environmental conditions and your selected location. Get clear explanations and helpful information through a simple conversation.',
  },
];

const PLATFORM_AREAS = [
  {
    title: 'Flood Risk Assessment',
    icon: ShieldAlert,
    intro:
      'Gives you a clear overview of the flood situation for your selected location based on available local information.',
    whatYouSee: [
      'The flood-risk level for the selected location, or a clear notice if it is unavailable.',
      'Important local weather and river information contributing to the assessment, when available.',
      'A simple summary of the flood situation in that area.',
    ],
    howToUnderstand: [
      'Read the displayed risk level or status first, and check if an assessment is available.',
      'Look at the available rainfall, water-level and river-discharge information.',
      'Understand which conditions may be contributing, or check what is marked unavailable.',
      'Use the displayed information together to understand the situation in the selected area.',
    ],
  },
  {
    title: 'Rainfall Monitoring',
    icon: CloudRain,
    intro:
      'Helps you view nearby rainfall observations and see how rainfall amounts have changed across recent dates.',
    whatYouSee: [
      'Available rainfall measurements for the selected location, when available.',
      'Rainfall changes over different dates.',
      'Graphs showing rainfall patterns and trends, or a note if records are unavailable.',
    ],
    howToUnderstand: [
      'Check the displayed rainfall measurements and their dates.',
      'Observe whether rainfall is increasing or decreasing.',
      'Compare recent measurements with earlier observations on the graph to understand changes.',
    ],
  },
  {
    title: 'Water-Level Monitoring',
    icon: Waves,
    intro:
      'Shows nearby river water-level observations so you can see how water levels have changed over time.',
    whatYouSee: [
      'Available water-level measurements from the nearest station, when available.',
      'Changes in water levels over time.',
      'Graphs showing historical water-level patterns, or a note if records are unavailable.',
    ],
    howToUnderstand: [
      'Observe the displayed water-level measurements and their recorded dates.',
      'Check whether the water level is rising, falling or remaining steady.',
      'Compare measurements from different dates to understand how the level has changed.',
    ],
  },
  {
    title: 'River Discharge',
    icon: Activity,
    intro:
      'Shows archived water-flow observations so you can understand past river-flow patterns near your area.',
    whatYouSee: [
      'Available archived information about the amount of water flowing through a river, when available.',
      'Changes in river flow across earlier dates.',
      'Graphs showing river-discharge patterns, or a note if records are unavailable.',
    ],
    howToUnderstand: [
      'Check the displayed river-flow measurements and the archived date range.',
      'Observe whether the flow is increasing or decreasing across those dates.',
      'Compare different dates to understand past changes in river flow.',
    ],
  },
];

const REPLAY_VIEWPORT = { once: true, amount: 0.06 } as const;

const FOOTER_LINKS = [
  { label: 'Home', to: '/' },
  { label: 'Enter Location', to: '/map' },
  { label: 'Dashboard', to: '/dashboard' },
  { label: 'AI Assistant', to: '/assistant' },
];

const FOOTER_PLATFORM_LINKS = [
  { label: 'Flood Risk Assessment', to: '/dashboard' },
  { label: 'Rainfall Monitoring', to: '/dashboard' },
  { label: 'Water-Level Monitoring', to: '/dashboard' },
  { label: 'River Discharge', to: '/dashboard' },
];

const FOOTER_ABOUT_LINKS = [
  { label: 'What is RescueNet-AI?', sectionId: 'heading-about' },
  { label: 'How It Works', sectionId: 'how-to-use' },
  { label: 'Why RescueNet-AI?', sectionId: 'heading-why' },
];

export const LandingPage: React.FC = () => {
  const navigate = useNavigate();
  const { selectedLocation, setSelectedLocation } = useRescueNet();
  const [data, setData] = useState<Awaited<ReturnType<typeof loadVerifiedStaticData>> | null>(null);
  const [scrollVal, setScrollVal] = useState(0);
  const shouldReduceMotion = useReducedMotion();
  const buttonLift = getButtonLiftProps(shouldReduceMotion);
  const cardFallVariants = shouldReduceMotion ? reducedMotionFadeVariants : scrollFallVariants;

  const { scrollYProgress } = useScroll();
  useMotionValueEvent(scrollYProgress, 'change', (latest) => {
    setScrollVal(latest);
  });

  const veilOpacity = useTransform(scrollYProgress, [0, 0.22, 0.85, 1], [0, 0.56, 0.66, 0.45]);

  useEffect(() => {
    void loadVerifiedStaticData().then(setData).catch(() => {});
  }, []);

  const handleSelectDistrict = (district: string, lat: number, lon: number) => {
    if (!data) return;
    const loc = resolveSelectedLocation(
      lat,
      lon,
      'district_click',
      data,
      district,
      `${district} District, Telangana`
    );
    setSelectedLocation(loc);
    navigate('/dashboard');
  };

  const scrollToSection = (sectionId: string) => {
    document.getElementById(sectionId)?.scrollIntoView({ behavior: 'smooth' });
  };

  const scrollToHowToUse = () => {
    scrollToSection('how-to-use');
  };

  return (
    <div className="relative overflow-x-clip bg-white text-[#202020]">
      {/* Persistent Minimal White Background & 3D Telangana Map */}
      <div className="fixed inset-0 top-0 z-0">
        <FloatingAtmosphere variant="full" showEclipseRing />

        {!data ? (
          <div className="flex h-full w-full items-center justify-center bg-transparent text-sm font-medium tracking-wide text-[#555555]">
            Loading 3D Telangana Map...
          </div>
        ) : data.districts.features.length > 0 ? (
          <HomeTelangana3D
            districts={data.districts}
            stations={data.stations}
            ndemSummary={data.ndemDistrictSummary}
            selectedDistrict={selectedLocation?.district ?? null}
            scrollProgress={scrollVal}
            onSelectDistrict={handleSelectDistrict}
          />
        ) : (
          <div className="pointer-events-none flex h-full w-full items-end justify-end p-6 sm:p-10">
            <SpatialFloat seed={0} amplitude={3.5}>
              <div className="pointer-events-auto max-w-xs rounded-2xl border border-[#E8E9E6] bg-white/96 px-4 py-3 text-xs font-medium text-[#454545] shadow-sm backdrop-blur-md">
                <p className="font-semibold text-[#202020]">3D Telangana Map Boundaries Unavailable</p>
                <p className="mt-1 font-medium leading-relaxed text-[#454545]">
                  Third-party boundary geometry is excluded from this clone. Supply local files per{' '}
                  <span className="font-semibold text-[#202020]">DATA_SOURCES.md</span> to enable the 3D map.
                </p>
              </div>
            </SpatialFloat>
          </div>
        )}

        <motion.div
          style={{ opacity: veilOpacity }}
          className="pointer-events-none absolute inset-0 bg-gradient-to-b from-white/25 via-[#F7F7F5]/90 to-[#F7F7F5]"
        />
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-0 hidden md:block"
          style={{
            background:
              'linear-gradient(90deg, rgba(255,255,255,0.99) 0%, rgba(255,255,255,0.96) 30%, rgba(255,255,255,0.62) 42%, rgba(255,255,255,0) 56%)',
          }}
        />
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-0 md:hidden"
          style={{
            background:
              'linear-gradient(180deg, rgba(255,255,255,0.92) 0%, rgba(255,255,255,0.68) 42%, rgba(255,255,255,0.08) 74%, rgba(255,255,255,0) 100%)',
          }}
        />
      </div>

      {/* Scrollable Homepage Content Layer */}
      <div className="pointer-events-none relative z-10">
        {/* 1. HERO SECTION */}
        <section className="mx-auto flex min-h-[calc(100vh-84px)] max-w-7xl flex-col justify-between px-5 pb-10 pt-10 sm:px-8 lg:px-10 lg:pt-14">
          <SpatialFloat seed={1} amplitude={3}>
            <motion.div
              initial="hidden"
              animate="visible"
              variants={scrollStaggerVariants}
              className="max-w-[33rem]"
            >
            <motion.h1
              variants={pageRevealVariants}
              className="font-serif text-3xl font-bold leading-[1.12] tracking-[-0.03em] text-[#202020] sm:text-5xl lg:text-[3.4rem] lg:leading-[1.1]"
            >
              Understanding Floods.
              <span className="mt-1.5 block text-[#347F76]">
                Protecting Lives.
              </span>
            </motion.h1>

            <motion.p
              variants={pageRevealVariants}
              className="mt-5 max-w-[31rem] text-base font-medium leading-[1.68] text-[#454545] sm:text-[17px]"
            >
              RescueNet-AI is an intelligent flood-risk assessment platform designed to help people
              explore flood-related environmental information across Telangana. By bringing together
              rainfall, water-level and river-discharge information with data-driven analysis, the
              platform helps users understand potential flood risks at their selected locations.
            </motion.p>

            <motion.div
              variants={pageRevealVariants}
              className="pointer-events-auto mt-8 flex flex-wrap items-center gap-4"
            >
              <motion.div {...buttonLift}>
                <Link
                  to="/map"
                  className="inline-flex items-center gap-2 rounded-full border border-[#347F76] bg-[#347F76] px-6 py-3 text-sm font-semibold tracking-normal text-white shadow-sm transition hover:border-[#2B6B63] hover:bg-[#2B6B63]"
                >
                  Explore Flood Risk
                  <ArrowRight className="h-4 w-4 text-white" />
                </Link>
              </motion.div>

              <motion.button
                type="button"
                onClick={scrollToHowToUse}
                {...buttonLift}
                className="inline-flex items-center gap-2 rounded-full border border-[#E8E9E6] bg-white px-6 py-3 text-sm font-semibold tracking-normal text-[#202020] shadow-sm transition hover:border-[#347F76]/40 hover:bg-[#F7F7F5]"
              >
                Learn How It Works
              </motion.button>
            </motion.div>
          </motion.div>
          </SpatialFloat>

          <SpatialFloat seed={2} amplitude={3}>
            <motion.div
              initial={{ opacity: 0, y: shouldReduceMotion ? 0 : -12 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 0.45, duration: 0.6 }}
              className="flex flex-col items-center gap-2 pt-6"
            >
            <span className="text-xs font-semibold uppercase tracking-[0.22em] text-[#555555]">
              Telangana Flood Risk Intelligence
            </span>
            <button
              type="button"
              onClick={scrollToHowToUse}
              aria-label="Scroll to How to Use RescueNet-AI"
              className="pointer-events-auto inline-flex flex-col items-center gap-1 rounded-full border border-[#E8E9E6] bg-white p-2 text-[#347F76] shadow-sm transition hover:border-[#347F76]/40 hover:bg-[#DCEFEB]/50"
            >
              <ChevronDown className="h-4 w-4" />
            </button>
          </motion.div>
          </SpatialFloat>
        </section>

        {/* 2. ABOUT RESCUENET-AI */}
        <section aria-labelledby="heading-about" className="mx-auto max-w-6xl px-6 py-16 sm:px-8 lg:py-24">
          <motion.div
            initial="hidden"
            whileInView="visible"
            viewport={REPLAY_VIEWPORT}
            variants={cardFallVariants}
            className="mb-10 text-center"
          >
            <p className="text-xs font-semibold uppercase tracking-[0.22em] text-[#347F76]">
              Platform Overview
            </p>
            <h2
              id="heading-about"
              className="mt-2.5 font-sans text-2xl font-bold leading-[1.15] tracking-tight text-[#202020] sm:text-3xl lg:text-4xl"
            >
              About RescueNet-AI
            </h2>
          </motion.div>

          <div className="pointer-events-auto grid gap-6 md:grid-cols-2">
            {ABOUT_PANELS.map(({ eyebrow, title, icon: Icon, description }, idx) => (
              <SpatialCard
                key={title}
                revealMode="none"
                floatSeed={idx + 1}
                floatAmplitude={4.5}
                initial="hidden"
                whileInView="visible"
                viewport={REPLAY_VIEWPORT}
                variants={getDirectionalFallVariants('center', shouldReduceMotion, (idx % 2) * 0.11)}
                tiltDegrees={1.8}
                className="h-full rounded-2xl border border-[#E8E9E6] bg-white p-7 shadow-[0_1px_2px_rgba(32,32,32,0.03)] transition-colors hover:border-[#347F76]/35 sm:p-8"
              >
                <div className="flex items-center gap-3.5">
                  <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl border border-[#E8E9E6] bg-[#F7F7F5] text-[#347F76]">
                    <Icon className="h-5 w-5" />
                  </div>
                  <div>
                    <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-[#347F76]">
                      {eyebrow}
                    </p>
                    <h3 className="mt-0.5 text-lg font-semibold tracking-tight text-[#202020] sm:text-xl">
                      {title}
                    </h3>
                  </div>
                </div>
                <p className="mt-4 text-sm font-medium leading-relaxed text-[#454545] sm:text-base">
                  {description}
                </p>
              </SpatialCard>
            ))}
          </div>
        </section>

        {/* 3. WHY RESCUENET-AI? */}
        <section aria-labelledby="heading-why" className="mx-auto max-w-6xl px-6 py-16 sm:px-8 lg:py-22">
          <motion.div
            initial="hidden"
            whileInView="visible"
            viewport={REPLAY_VIEWPORT}
            variants={cardFallVariants}
            className="mb-10 text-center"
          >
            <p className="text-xs font-semibold uppercase tracking-[0.22em] text-[#347F76]">
              Core Capabilities
            </p>
            <h2
              id="heading-why"
              className="mt-2.5 font-sans text-2xl font-bold leading-[1.15] tracking-tight text-[#202020] sm:text-3xl lg:text-4xl"
            >
              Why RescueNet-AI?
            </h2>
          </motion.div>

          <div className="pointer-events-auto grid gap-6 md:grid-cols-3">
            {WHY_RESCUENET_CARDS.map(({ title, icon: Icon, description }, idx) => (
              <SpatialCard
                key={title}
                revealMode="none"
                floatSeed={idx + 5}
                floatAmplitude={4.5}
                initial="hidden"
                whileInView="visible"
                viewport={REPLAY_VIEWPORT}
                variants={getDirectionalFallVariants('center', shouldReduceMotion, idx * 0.11)}
                tiltDegrees={2}
                className="h-full rounded-2xl border border-[#E8E9E6] bg-white p-7 shadow-[0_1px_2px_rgba(32,32,32,0.03)] transition-colors hover:border-[#347F76]/35"
              >
                <div className="flex h-11 w-11 items-center justify-center rounded-xl border border-[#E8E9E6] bg-[#F7F7F5] text-[#347F76]">
                  <Icon className="h-5 w-5" />
                </div>
                <h3 className="mt-5 text-lg font-semibold tracking-tight text-[#202020] sm:text-xl">
                  {title}
                </h3>
                <p className="mt-3 text-sm font-medium leading-relaxed text-[#454545]">
                  {description}
                </p>
              </SpatialCard>
            ))}
          </div>
        </section>

        {/* 4. HOW TO USE RESCUENET-AI (LEFT -> RIGHT -> LEFT -> RIGHT Scroll Sequence) */}
        <section
          id="how-to-use"
          aria-labelledby="heading-how-to-use"
          className="mx-auto max-w-6xl px-6 py-16 sm:px-8 lg:py-24"
        >
          <motion.div
            initial="hidden"
            whileInView="visible"
            viewport={REPLAY_VIEWPORT}
            variants={cardFallVariants}
            className="mb-12 text-center"
          >
            <p className="text-xs font-semibold uppercase tracking-[0.22em] text-[#347F76]">
              Step-by-Step Workflow
            </p>
            <h2
              id="heading-how-to-use"
              className="mt-2.5 font-sans text-2xl font-bold leading-[1.15] tracking-tight text-[#202020] sm:text-3xl lg:text-4xl"
            >
              How to Use RescueNet-AI
            </h2>
          </motion.div>

          <div className="pointer-events-auto grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-4">
            {HOW_TO_USE_STEPS.map(({ step, title, direction, icon: Icon, description }, idx) => (
              <SpatialCard
                key={step}
                revealMode="none"
                floatSeed={idx + 9}
                floatAmplitude={4.5}
                variants={getDirectionalFallVariants(direction, shouldReduceMotion, idx * 0.13)}
                initial="hidden"
                whileInView="visible"
                viewport={REPLAY_VIEWPORT}
                data-step-direction={direction}
                tiltDegrees={2}
                className="flex h-full flex-col justify-between rounded-2xl border border-[#E8E9E6] bg-white p-6 shadow-[0_1px_2px_rgba(32,32,32,0.03)] transition-colors hover:border-[#347F76]/35"
              >
                <div>
                  <div className="flex items-center justify-between gap-3">
                    <span className="inline-flex items-center rounded-full border border-[#DCEFEB] bg-[#DCEFEB] px-3.5 py-1 text-xs font-semibold uppercase tracking-[0.14em] text-[#347F76]">
                      {step}
                    </span>
                    <div className="flex h-10 w-10 items-center justify-center rounded-xl border border-[#E8E9E6] bg-[#F7F7F5] text-[#347F76]">
                      <Icon className="h-5 w-5" />
                    </div>
                  </div>
                  <h3 className="mt-5 text-lg font-semibold tracking-tight text-[#202020] sm:text-xl">
                    {title}
                  </h3>
                  <p className="mt-3 text-sm font-medium leading-relaxed text-[#454545]">
                    {description}
                  </p>
                </div>

                <div className="mt-6 h-px w-full bg-[#E8E9E6]" />
              </SpatialCard>
            ))}
          </div>
        </section>

        {/* 5. EXPLORE THE PLATFORM */}
        <section
          aria-labelledby="heading-explore"
          className="mx-auto max-w-6xl px-6 py-16 sm:px-8 lg:py-24"
        >
          <motion.div
            initial="hidden"
            whileInView="visible"
            viewport={REPLAY_VIEWPORT}
            variants={cardFallVariants}
            className="mb-10 text-center"
          >
            <p className="text-xs font-semibold uppercase tracking-[0.22em] text-[#347F76]">
              Monitoring &amp; Analysis
            </p>
            <h2
              id="heading-explore"
              className="mt-2.5 font-sans text-2xl font-bold leading-[1.15] tracking-tight text-[#202020] sm:text-3xl lg:text-4xl"
            >
              Explore the Platform
            </h2>
          </motion.div>

          <div className="pointer-events-auto grid gap-6 md:grid-cols-2">
            {PLATFORM_AREAS.map(({ title, icon: Icon, intro, whatYouSee, howToUnderstand }, idx) => (
              <SpatialCard
                key={title}
                revealMode="none"
                floatSeed={idx + 13}
                floatAmplitude={4}
                initial="hidden"
                whileInView="visible"
                viewport={REPLAY_VIEWPORT}
                variants={getDirectionalFallVariants('center', shouldReduceMotion, (idx % 2) * 0.12)}
                tiltDegrees={1.8}
                className="flex h-full flex-col rounded-2xl border border-[#E8E9E6] bg-white p-7 shadow-[0_1px_2px_rgba(32,32,32,0.03)] transition-colors hover:border-[#347F76]/35 sm:p-8"
              >
                <div className="flex items-center gap-3.5">
                  <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl border border-[#E8E9E6] bg-[#F7F7F5] text-[#347F76]">
                    <Icon className="h-5 w-5" />
                  </div>
                  <h3 className="text-lg font-semibold tracking-tight text-[#202020] sm:text-xl">
                    {title}
                  </h3>
                </div>

                <p className="mt-4 text-sm font-medium leading-relaxed text-[#454545]">
                  {intro}
                </p>

                <div className="my-5 h-px w-full bg-[#E8E9E6]" />

                <div className="space-y-5">
                  <div>
                    <h4 className="flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.16em] text-[#347F76]">
                      <span className="h-1.5 w-1.5 rounded-full bg-[#347F76]" aria-hidden="true" />
                      What You&apos;ll See
                    </h4>
                    <ul className="mt-2.5 space-y-2">
                      {whatYouSee.map((item) => (
                        <li key={item} className="flex items-start gap-2.5 text-sm font-medium leading-relaxed text-[#202020]">
                          <span
                            aria-hidden="true"
                            className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-[#347F76]"
                          />
                          <span>{item}</span>
                        </li>
                      ))}
                    </ul>
                  </div>

                  <div className="border-t border-[#E8E9E6] pt-4">
                    <h4 className="flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.16em] text-[#277FA8]">
                      <span className="h-1.5 w-1.5 rounded-full bg-[#277FA8]" aria-hidden="true" />
                      How to Understand It
                    </h4>
                    <ol className="mt-2.5 space-y-2">
                      {howToUnderstand.map((step, sIdx) => (
                        <li key={step} className="flex items-start gap-2.5 text-sm font-medium leading-relaxed text-[#454545]">
                          <span className="mt-0.5 inline-flex h-5 w-5 shrink-0 items-center justify-center rounded-full border border-[#E8E9E6] bg-[#F7F7F5] text-[10px] font-semibold text-[#347F76]">
                            {sIdx + 1}
                          </span>
                          <span>{step}</span>
                        </li>
                      ))}
                    </ol>
                  </div>
                </div>
              </SpatialCard>
            ))}
          </div>

          <motion.div
            initial="hidden"
            whileInView="visible"
            viewport={REPLAY_VIEWPORT}
            variants={cardFallVariants}
            className="pointer-events-auto mt-10 flex flex-wrap items-center justify-center gap-4"
          >
            <motion.div {...buttonLift}>
              <Link
                to="/dashboard"
                className="inline-flex items-center gap-2 rounded-full border border-[#347F76] bg-[#347F76] px-6 py-3 text-sm font-semibold tracking-normal text-white shadow-sm transition hover:border-[#2B6B63] hover:bg-[#2B6B63]"
              >
                <LayoutDashboard className="h-4 w-4" />
                Open Dashboard
              </Link>
            </motion.div>
            <motion.div {...buttonLift}>
              <Link
                to="/assistant"
                className="inline-flex items-center gap-2 rounded-full border border-[#E8E9E6] bg-white px-6 py-3 text-sm font-semibold tracking-normal text-[#202020] shadow-sm transition hover:border-[#347F76]/40 hover:bg-[#F7F7F5]"
              >
                <Bot className="h-4 w-4 text-[#347F76]" />
                Open AI Assistant
              </Link>
            </motion.div>
          </motion.div>
        </section>

        {/* 6. FULL-WIDTH MINIMAL PROFESSIONAL FOOTER */}
        <footer className="pointer-events-auto relative mt-12 w-full overflow-hidden border-t border-[#E8E9E6] bg-[#F7F7F5] text-[#454545]">
          <div className="relative mx-auto max-w-7xl px-6 pb-10 pt-16 sm:px-10 lg:px-12 lg:pt-20">
            <div className="grid grid-cols-1 gap-10 sm:grid-cols-2 lg:grid-cols-4 lg:gap-12">
              {/* Column 1 - Brand */}
              <div className="space-y-4">
                <div className="flex items-center gap-2.5 text-xl font-bold tracking-tight text-[#202020]">
                  <div className="flex h-9 w-9 items-center justify-center rounded-lg border border-[#E8E9E6] bg-white text-[#347F76]">
                    <Compass className="h-5 w-5" />
                  </div>
                  <span>
                    RescueNet<span className="text-[#347F76]">-AI</span>
                  </span>
                </div>
                <div className="h-px w-14 bg-[#E8E9E6]" />
                <p className="text-sm font-medium leading-relaxed text-[#454545]">
                  Understanding flood conditions across Telangana through location-based flood-risk
                  assessment and environmental information.
                </p>
              </div>

              {/* Column 2 - Quick Navigation */}
              <div className="lg:border-l lg:border-[#E8E9E6] lg:pl-8">
                <h3 className="text-sm font-semibold uppercase tracking-[0.16em] text-[#202020]">
                  Quick Navigation
                </h3>
                <div className="mt-3 h-px w-12 bg-[#E8E9E6]" />
                <nav aria-label="Footer navigation" className="mt-5 flex flex-col space-y-3">
                  {FOOTER_LINKS.map(({ label, to }) => (
                    <Link
                      key={to}
                      to={to}
                      className="w-fit text-sm font-semibold text-[#454545] transition-all duration-200 hover:translate-x-1 hover:text-[#347F76]"
                    >
                      {label}
                    </Link>
                  ))}
                </nav>
              </div>

              {/* Column 3 - Explore the Platform */}
              <div className="lg:border-l lg:border-[#E8E9E6] lg:pl-8">
                <h3 className="text-sm font-semibold uppercase tracking-[0.16em] text-[#202020]">
                  Explore the Platform
                </h3>
                <div className="mt-3 h-px w-12 bg-[#E8E9E6]" />
                <ul className="mt-5 flex flex-col space-y-3">
                  {FOOTER_PLATFORM_LINKS.map(({ label, to }) => (
                    <li key={label}>
                      <Link
                        to={to}
                        className="inline-block text-sm font-semibold text-[#454545] transition-all duration-200 hover:translate-x-1 hover:text-[#347F76]"
                      >
                        {label}
                      </Link>
                    </li>
                  ))}
                </ul>
              </div>

              {/* Column 4 - About the Application */}
              <div className="lg:border-l lg:border-[#E8E9E6] lg:pl-8">
                <h3 className="text-sm font-semibold uppercase tracking-[0.16em] text-[#202020]">
                  About the Application
                </h3>
                <div className="mt-3 h-px w-12 bg-[#E8E9E6]" />
                <ul className="mt-5 flex flex-col space-y-3">
                  {FOOTER_ABOUT_LINKS.map(({ label, sectionId }) => (
                    <li key={label}>
                      <button
                        type="button"
                        onClick={() => scrollToSection(sectionId)}
                        className="text-left text-sm font-semibold text-[#454545] transition-all duration-200 hover:translate-x-1 hover:text-[#347F76]"
                      >
                        {label}
                      </button>
                    </li>
                  ))}
                </ul>
              </div>
            </div>

            {/* Bottom Footer Strip */}
            <div className="mt-12 flex flex-col items-start justify-between gap-3 border-t border-[#E8E9E6] pt-7 text-xs font-medium text-[#555555] sm:flex-row sm:items-center">
              <p className="font-semibold text-[#202020]">© 2026 RescueNet-AI.</p>
              <p className="font-medium text-[#454545]">
                Built to make flood-related information easier to understand.
              </p>
            </div>
          </div>
        </footer>
      </div>
    </div>
  );
};
