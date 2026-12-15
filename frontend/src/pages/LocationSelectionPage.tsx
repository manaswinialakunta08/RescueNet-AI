import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { AnimatePresence, LayoutGroup, motion, useReducedMotion } from 'framer-motion';
import { ArrowRight, ChevronDown, X } from 'lucide-react';
import { useRescueNet } from '../context/RescueNetContext';
import {
  loadVerifiedAdminHierarchy,
  loadVerifiedStaticData,
  resolveSelectedLocation,
  searchTelanganaPlacesRemote,
} from '../services/locationService';
import type {
  AdminDistrictEntry,
  AdminMandalEntry,
  TelanganaAdminHierarchy,
} from '../types/api';
import { computeFeatureCentroid, findDistrictForCoordinates } from '../utils/geo';
import { FloatingAtmosphere } from '../components/motion/FloatingAtmosphere';
import { Navigation3DMap, type NavigationFocusTarget } from '../components/maps/Navigation3DMap';
import { SMOOTH_EASE, SPATIAL_SPRING } from '../components/motion/spatialMotionPresets';

interface AutocompleteOption {
  id: string;
  label: string;
  meta?: string;
  latitude: number;
  longitude: number;
  district: string;
  lgd?: string;
  mandal?: string;
  hasExactCoords?: boolean;
  aliases?: string[];
}

interface AutocompleteFieldProps {
  id: string;
  label: string;
  placeholder: string;
  value: string;
  options: AutocompleteOption[];
  minCharsToShow: number;
  maxItems?: number;
  selectedLabel?: string | null;
  promptWhenShort?: string;
  emptyMessage: string;
  disabled?: boolean;
  onInputChange: (text: string) => void;
  onSelect: (opt: AutocompleteOption) => void;
  onClear: () => void;
}

const MAX_VISIBLE_SUGGESTIONS = 15;

const HEADING_WORDS = [
  { text: 'SELECT', accent: false, glowIndices: [0, 5] },
  { text: 'YOUR', accent: false, glowIndices: [] },
  { text: 'LOCATION', accent: true, glowIndices: [0, 3, 7] },
];

// Verified alternate spellings for Telangana LGD districts
const DISTRICT_SEARCH_ALIASES: Record<string, string[]> = {
  Jagtial: ['Jagitial'],
  Mahabubnagar: ['Mahbubnagar'],
  'Ranga Reddy': ['Rangareddy'],
  'Kumuram Bheem Asifabad': ['Komaram Bheem', 'Asifabad'],
  'Jayashankar Bhupalpally': ['Bhupalpally'],
  'Bhadradri Kothagudem': ['Kothagudem', 'Bhadradri'],
  'Jogulamba Gadwal': ['Gadwal'],
  'Rajanna Sircilla': ['Sircilla'],
  'Yadadri Bhuvanagiri': ['Bhuvanagiri', 'Bhongir'],
};

function normalizeSearchText(raw: string): string {
  return raw
    .toLowerCase()
    .replace(/[-_]+/g, ' ')
    .replace(/\s+/g, ' ')
    .trim();
}

/**
 * Pure, case-insensitive ranking: prefix matches first, then substring/alias matches.
 * When minCharsToShow === 0 and the current value matches an already-selected item,
 * displays all options so users can immediately switch districts without clearing first.
 */
export function filterAutocompleteOptions(
  options: AutocompleteOption[],
  rawQuery: string,
  minCharsToShow: number,
  maxItems = MAX_VISIBLE_SUGGESTIONS,
  selectedLabel: string | null = null
): AutocompleteOption[] {
  const q = normalizeSearchText(rawQuery);

  if (minCharsToShow === 0 && (!q || (selectedLabel && q === normalizeSearchText(selectedLabel)))) {
    return options.slice(0, maxItems);
  }

  if (q.length < minCharsToShow) {
    return minCharsToShow === 0 ? options : [];
  }

  const startsWith: AutocompleteOption[] = [];
  const contains: AutocompleteOption[] = [];

  for (const opt of options) {
    const normLabel = normalizeSearchText(opt.label);
    const normMeta = opt.meta ? normalizeSearchText(opt.meta) : '';
    const aliasHit = opt.aliases?.some((a) => normalizeSearchText(a).includes(q)) ?? false;

    if (normLabel.startsWith(q)) {
      startsWith.push(opt);
    } else if (normLabel.includes(q) || normMeta.includes(q) || aliasHit) {
      contains.push(opt);
    }
  }

  return [...startsWith, ...contains].slice(0, maxItems);
}

const AutocompleteField: React.FC<AutocompleteFieldProps> = ({
  id,
  label,
  placeholder,
  value,
  options,
  minCharsToShow,
  maxItems = MAX_VISIBLE_SUGGESTIONS,
  selectedLabel = null,
  promptWhenShort,
  emptyMessage,
  disabled = false,
  onInputChange,
  onSelect,
  onClear,
}) => {
  const [open, setOpen] = useState(false);
  const [activeIndex, setActiveIndex] = useState(-1);
  const [browseAllOnOpen, setBrowseAllOnOpen] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const handleOutside = (e: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setOpen(false);
        setActiveIndex(-1);
        setBrowseAllOnOpen(false);
      }
    };
    document.addEventListener('mousedown', handleOutside);
    return () => document.removeEventListener('mousedown', handleOutside);
  }, []);

  const trimmedLen = value.trim().length;
  const filtered = useMemo(
    () =>
      filterAutocompleteOptions(
        options,
        value,
        minCharsToShow,
        maxItems,
        browseAllOnOpen ? selectedLabel : null
      ),
    [options, value, minCharsToShow, maxItems, browseAllOnOpen, selectedLabel]
  );

  useEffect(() => {
    setActiveIndex(-1);
  }, [value, options]);

  const needsMoreChars = trimmedLen < minCharsToShow;

  const openDropdown = () => {
    setOpen(true);
    if (minCharsToShow === 0 && selectedLabel && normalizeSearchText(value) === normalizeSearchText(selectedLabel)) {
      setBrowseAllOnOpen(true);
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Escape') {
      setOpen(false);
      setActiveIndex(-1);
      setBrowseAllOnOpen(false);
      return;
    }

    if (e.key === 'ArrowDown') {
      e.preventDefault();
      if (!open) {
        openDropdown();
        if (!needsMoreChars && filtered.length > 0) setActiveIndex(0);
      } else if (!needsMoreChars && filtered.length > 0) {
        setActiveIndex((prev) => (prev + 1) % filtered.length);
      }
      return;
    }

    if (e.key === 'ArrowUp') {
      e.preventDefault();
      if (open && !needsMoreChars && filtered.length > 0) {
        setActiveIndex((prev) => (prev <= 0 ? filtered.length - 1 : prev - 1));
      }
      return;
    }

    if (e.key === 'Enter' && open && !needsMoreChars && filtered.length > 0) {
      const target = activeIndex >= 0 ? filtered[activeIndex] : filtered.length === 1 ? filtered[0] : null;
      if (target) {
        e.preventDefault();
        onSelect(target);
        setOpen(false);
        setActiveIndex(-1);
        setBrowseAllOnOpen(false);
      }
    }
  };

  return (
    <div ref={containerRef} className="flex flex-col">
      <label
        htmlFor={id}
        className="mb-2 text-sm font-semibold tracking-wide text-[#F4FAFF]"
      >
        {label}
      </label>

      <div className="relative">
        <input
          id={id}
          type="text"
          role="combobox"
          autoComplete="off"
          aria-expanded={open}
          aria-controls={`${id}-listbox`}
          aria-autocomplete="list"
          aria-activedescendant={
            open && activeIndex >= 0 && filtered[activeIndex]
              ? `${id}-option-${activeIndex}`
              : undefined
          }
          disabled={disabled}
          value={value}
          placeholder={placeholder}
          onFocus={openDropdown}
          onClick={openDropdown}
          onKeyDown={handleKeyDown}
          onChange={(e) => {
            setBrowseAllOnOpen(false);
            onInputChange(e.target.value);
            setOpen(true);
          }}
          className="h-12 w-full rounded-xl border border-white/25 bg-[#030712]/95 pl-4 pr-14 text-base font-medium text-[#F4FAFF] placeholder-slate-300 shadow-[inset_0_2px_8px_rgba(0,0,0,0.75)] transition duration-200 hover:border-white/45 focus:border-[#00D9FF]/80 focus:bg-[#050b18] focus:shadow-[0_0_20px_rgba(0,217,255,0.22)] focus:outline-none disabled:cursor-not-allowed disabled:opacity-45"
        />

        <div className="absolute inset-y-0 right-3 flex items-center gap-1">
          {value && !disabled && (
            <button
              type="button"
              aria-label={`Clear ${label}`}
              onClick={() => {
                setBrowseAllOnOpen(false);
                onClear();
                setOpen(false);
                setActiveIndex(-1);
              }}
              className="rounded-lg p-1 text-slate-200 transition hover:bg-white/10 hover:text-white"
            >
              <X className="h-4 w-4" />
            </button>
          )}
          <button
            type="button"
            tabIndex={-1}
            disabled={disabled}
            aria-label={`Toggle ${label} suggestions`}
            onClick={() => {
              if (open) {
                setOpen(false);
                setBrowseAllOnOpen(false);
              } else {
                openDropdown();
              }
            }}
            className="rounded-lg p-1 text-[#00D9FF]/80 transition hover:text-[#00D9FF] disabled:opacity-40"
          >
            <ChevronDown
              className={`h-5 w-5 transition-transform duration-150 ${open ? 'rotate-180' : ''}`}
            />
          </button>
        </div>

        <AnimatePresence>
          {open && !disabled && (
            <motion.ul
              id={`${id}-listbox`}
              role="listbox"
              aria-label={label}
              initial={{ opacity: 0, y: -6, scale: 0.985 }}
              animate={{ opacity: 1, y: 0, scale: 1 }}
              exit={{ opacity: 0, y: -4, scale: 0.985 }}
              transition={{ duration: 0.18, ease: SMOOTH_EASE }}
              className="absolute left-0 right-0 top-full z-40 mt-2 max-h-64 overflow-y-auto rounded-2xl border border-white/30 bg-[#050b1a]/98 p-1.5 shadow-2xl backdrop-blur-xl"
            >
              {needsMoreChars ? (
                <li className="px-3.5 py-3 text-sm font-medium text-slate-200">
                  {promptWhenShort || `Type at least ${minCharsToShow} letters to search.`}
                </li>
              ) : filtered.length > 0 ? (
                filtered.map((opt, idx) => {
                  const isSelected = normalizeSearchText(opt.label) === normalizeSearchText(value);
                  const isHighlighted = idx === activeIndex;
                  return (
                    <li
                      key={opt.id}
                      id={`${id}-option-${idx}`}
                      role="option"
                      aria-selected={isSelected || isHighlighted}
                    >
                      <button
                        type="button"
                        onClick={() => {
                          onSelect(opt);
                          setOpen(false);
                          setActiveIndex(-1);
                        }}
                        className={`flex w-full items-center justify-between rounded-xl px-3.5 py-3 text-left text-sm transition ${
                          isHighlighted
                            ? 'bg-white/15 text-[#F4FAFF]'
                            : 'text-[#F4FAFF] hover:bg-white/10 hover:text-white'
                        }`}
                      >
                        <span className="font-semibold">{opt.label}</span>
                        {opt.meta && (
                          <span className="ml-3 shrink-0 text-xs font-medium text-[#00D9FF]">{opt.meta}</span>
                        )}
                      </button>
                    </li>
                  );
                })
              ) : (
                <li className="px-3.5 py-3 text-sm font-medium text-slate-200">{emptyMessage}</li>
              )}
            </motion.ul>
          )}
        </AnimatePresence>
      </div>
    </div>
  );
};

function matchesDistrictName(entry: AdminDistrictEntry, rawInput: string): boolean {
  const q = normalizeSearchText(rawInput);
  if (!q) return false;
  if (normalizeSearchText(entry.name) === q) return true;
  const aliases = DISTRICT_SEARCH_ALIASES[entry.name] ?? [];
  return aliases.some((a) => normalizeSearchText(a) === q);
}

export const LocationSelectionPage: React.FC = () => {
  const navigate = useNavigate();
  const { selectedLocation, setSelectedLocation } = useRescueNet();

  const [staticData, setStaticData] = useState<Awaited<ReturnType<typeof loadVerifiedStaticData>> | null>(null);
  const [adminHierarchy, setAdminHierarchy] = useState<TelanganaAdminHierarchy | null>(null);

  const [districtInput, setDistrictInput] = useState(selectedLocation?.district ?? '');
  const [selectedDistrictEntry, setSelectedDistrictEntry] = useState<AdminDistrictEntry | null>(null);

  const [mandalInput, setMandalInput] = useState('');
  const [selectedMandalEntry, setSelectedMandalEntry] = useState<AdminMandalEntry | null>(null);

  const [villageInput, setVillageInput] = useState('');
  const [selectedVillageOpt, setSelectedVillageOpt] = useState<AutocompleteOption | null>(null);
  const [remotePlaceOptions, setRemotePlaceOptions] = useState<AutocompleteOption[]>([]);

  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [directoryLoading, setDirectoryLoading] = useState<boolean>(true);
  const [directoryError, setDirectoryError] = useState<string | null>(null);
  const [gpsBeacon, setGpsBeacon] = useState<{ lat: number; lon: number } | null>(null);
  const mountedRef = useRef(true);

  const loadDirectories = useCallback(() => {
    setDirectoryLoading(true);
    setDirectoryError(null);

    void loadVerifiedAdminHierarchy()
      .then((h) => {
        if (!mountedRef.current) return;
        setAdminHierarchy(h);
        setDirectoryLoading(false);
      })
      .catch(() => {
        if (!mountedRef.current) return;
        setDirectoryLoading(false);
        setDirectoryError(
          'Unable to load Telangana district and mandal directory. Supply or build telangana_admin_hierarchy.json per DATA_SOURCES.md and README.md.'
        );
      });

    void loadVerifiedStaticData()
      .then((s) => {
        if (!mountedRef.current) return;
        setStaticData(s);
      })
      .catch(() => {
        if (!mountedRef.current) return;
        setErrorMsg((prev) => prev ?? 'Some map reference layers failed to load. You can still select a location or retry.');
      });
  }, []);

  useEffect(() => {
    mountedRef.current = true;
    loadDirectories();
    return () => {
      mountedRef.current = false;
    };
  }, [loadDirectories]);

  // Build all 33 District options from verified hierarchy (or GeoJSON fallback)
  const districtOptions = useMemo<AutocompleteOption[]>(() => {
    if (adminHierarchy) {
      return adminHierarchy.districts.map((d) => ({
        id: `dist-${d.lgd}`,
        label: d.name,
        latitude: d.lat,
        longitude: d.lon,
        district: d.name,
        lgd: d.lgd,
        aliases: DISTRICT_SEARCH_ALIASES[d.name],
      }));
    }
    if (staticData) {
      return staticData.districts.features
        .map((feat) => {
          const name = String(feat.properties.district ?? '');
          const lgd = String(feat.properties.d_code_lgd ?? '');
          const [lat, lon] = computeFeatureCentroid(feat);
          return {
            id: `dist-gj-${name}`,
            label: name,
            latitude: Number(lat.toFixed(5)),
            longitude: Number(lon.toFixed(5)),
            district: name,
            lgd,
            aliases: DISTRICT_SEARCH_ALIASES[name],
          };
        })
        .sort((a, b) => a.label.localeCompare(b.label));
    }
    return [];
  }, [adminHierarchy, staticData]);

  // Synchronize pre-selected context district once on initial load without overriding manual clears
  const didSyncContext = useRef(false);
  useEffect(() => {
    if (didSyncContext.current || !adminHierarchy || !selectedLocation?.district) return;
    didSyncContext.current = true;
    const match = adminHierarchy.districts.find((d) =>
      matchesDistrictName(d, selectedLocation.district ?? '')
    );
    if (match) {
      setSelectedDistrictEntry(match);
      setDistrictInput(match.name);
    }
  }, [adminHierarchy, selectedLocation]);

  const activeDistrictEntry = useMemo(() => {
    if (selectedDistrictEntry) return selectedDistrictEntry;
    if (!adminHierarchy) return null;
    return adminHierarchy.districts.find((d) => matchesDistrictName(d, districtInput)) ?? null;
  }, [selectedDistrictEntry, adminHierarchy, districtInput]);

  // Load all Mandals belonging strictly to the selected District
  const mandalOptions = useMemo<AutocompleteOption[]>(() => {
    if (!activeDistrictEntry) return [];
    return activeDistrictEntry.mandals.map((m) => ({
      id: `mandal-${m.code}`,
      label: m.name,
      meta: `${m.villages.length} villages`,
      latitude: m.lat,
      longitude: m.lon,
      district: activeDistrictEntry.name,
      mandal: m.name,
    }));
  }, [activeDistrictEntry]);

  const activeMandalEntry = useMemo(() => {
    if (selectedMandalEntry) return selectedMandalEntry;
    if (!activeDistrictEntry) return null;
    const q = normalizeSearchText(mandalInput);
    if (!q) return null;
    return activeDistrictEntry.mandals.find((m) => normalizeSearchText(m.name) === q) ?? null;
  }, [selectedMandalEntry, activeDistrictEntry, mandalInput]);

  // Load all Villages belonging strictly to the selected Mandal
  const localVillageOptions = useMemo<AutocompleteOption[]>(() => {
    if (!activeDistrictEntry || !activeMandalEntry) return [];
    return activeMandalEntry.villages.map((tuple) => {
      const [code, name, pin, optLat, optLon] = tuple;
      const hasExactCoords = typeof optLat === 'number' && typeof optLon === 'number';
      return {
        id: `village-${code}`,
        label: name,
        meta: pin ? `PIN ${pin}` : activeMandalEntry.name,
        latitude: hasExactCoords ? optLat : activeMandalEntry.lat,
        longitude: hasExactCoords ? optLon : activeMandalEntry.lon,
        district: activeDistrictEntry.name,
        mandal: activeMandalEntry.name,
        hasExactCoords,
      };
    });
  }, [activeDistrictEntry, activeMandalEntry]);

  // Optional Photon place lookup (for urban localities/towns) strictly verified inside the District
  useEffect(() => {
    if (!staticData || !activeDistrictEntry || !activeMandalEntry || selectedVillageOpt) {
      setRemotePlaceOptions([]);
      return;
    }
    const q = villageInput.trim();
    if (q.length < 3) {
      setRemotePlaceOptions([]);
      return;
    }

    const controller = new AbortController();
    const timer = window.setTimeout(() => {
      const scoped = `${q}, ${activeMandalEntry.name}, ${activeDistrictEntry.name}`;
      void searchTelanganaPlacesRemote(scoped, staticData, controller.signal)
        .then((hits) => {
          const matched: AutocompleteOption[] = hits
            .filter((h) => h.district?.toLowerCase() === activeDistrictEntry.name.toLowerCase())
            .map((h, idx) => ({
              id: `remote-${idx}-${h.label}`,
              label: h.label,
              meta: h.subtitle,
              latitude: h.latitude,
              longitude: h.longitude,
              district: activeDistrictEntry.name,
              mandal: activeMandalEntry.name,
              hasExactCoords: true,
            }));
          setRemotePlaceOptions(matched);
        })
        .catch(() => {});
    }, 320);

    return () => {
      controller.abort();
      window.clearTimeout(timer);
    };
  }, [staticData, activeDistrictEntry, activeMandalEntry, villageInput, selectedVillageOpt]);

  const combinedVillageOptions = useMemo(() => {
    if (!remotePlaceOptions.length) return localVillageOptions;
    const seen = new Set(localVillageOptions.map((v) => v.label.toLowerCase()));
    const extras = remotePlaceOptions.filter((r) => !seen.has(r.label.toLowerCase()));
    return [...localVillageOptions, ...extras];
  }, [localVillageOptions, remotePlaceOptions]);

  const activeVillageOpt = useMemo(() => {
    if (selectedVillageOpt) return selectedVillageOpt;
    if (!activeMandalEntry) return null;
    const q = normalizeSearchText(villageInput);
    if (!q) return null;
    return combinedVillageOptions.find((v) => normalizeSearchText(v.label) === q) ?? null;
  }, [selectedVillageOpt, activeMandalEntry, villageInput, combinedVillageOptions]);

  const isDistrictValid = Boolean(activeDistrictEntry);
  const isMandalValid = Boolean(activeDistrictEntry && activeMandalEntry);
  const isAllValid = Boolean(activeDistrictEntry && activeMandalEntry && activeVillageOpt);

  // Derive verified geographical coordinates & 3D aerial camera target for Navigation3DMap
  const { mapFocusTarget, mapSelectedCoords } = useMemo<{
    mapFocusTarget: NavigationFocusTarget | null;
    mapSelectedCoords: { lat: number; lon: number } | null;
  }>(() => {
    if (activeVillageOpt) {
      return {
        mapFocusTarget: {
          lat: activeVillageOpt.latitude,
          lon: activeVillageOpt.longitude,
          zoom: activeVillageOpt.hasExactCoords ? 13.2 : 12.4,
          pitch: 65,
          bearing: -16,
        },
        mapSelectedCoords: {
          lat: activeVillageOpt.latitude,
          lon: activeVillageOpt.longitude,
        },
      };
    }
    if (activeMandalEntry) {
      return {
        mapFocusTarget: {
          lat: activeMandalEntry.lat,
          lon: activeMandalEntry.lon,
          zoom: 11.9,
          pitch: 65,
          bearing: -20,
        },
        mapSelectedCoords: {
          lat: activeMandalEntry.lat,
          lon: activeMandalEntry.lon,
        },
      };
    }
    if (activeDistrictEntry) {
      return {
        mapFocusTarget: {
          lat: activeDistrictEntry.lat,
          lon: activeDistrictEntry.lon,
          zoom: 10.9,
          pitch: 64,
          bearing: -14,
        },
        mapSelectedCoords: {
          lat: activeDistrictEntry.lat,
          lon: activeDistrictEntry.lon,
        },
      };
    }
    if (gpsBeacon) {
      return {
        mapFocusTarget: {
          lat: gpsBeacon.lat,
          lon: gpsBeacon.lon,
          zoom: 12.2,
          pitch: 65,
          bearing: -18,
        },
        mapSelectedCoords: gpsBeacon,
      };
    }
    return { mapFocusTarget: null, mapSelectedCoords: null };
  }, [activeDistrictEntry, activeMandalEntry, activeVillageOpt, gpsBeacon]);

  const handleCurrentLocation = useCallback(
    (lat: number, lon: number) => {
      setGpsBeacon({ lat, lon });
      if (!staticData || !adminHierarchy) return;
      const hit = findDistrictForCoordinates(lat, lon, staticData.districts);
      if (!hit) return;
      const match = adminHierarchy.districts.find((d) => matchesDistrictName(d, hit.district));
      if (match) {
        setDistrictInput(match.name);
        setSelectedDistrictEntry(match);
        setMandalInput('');
        setSelectedMandalEntry(null);
        setVillageInput('');
        setSelectedVillageOpt(null);
        setRemotePlaceOptions([]);
        setErrorMsg(null);
      }
    },
    [staticData, adminHierarchy]
  );

  const handleDistrictChange = (val: string) => {
    setDistrictInput(val);
    setSelectedDistrictEntry(null);
    // Reset child Mandal and Village fields whenever parent District changes
    setMandalInput('');
    setSelectedMandalEntry(null);
    setVillageInput('');
    setSelectedVillageOpt(null);
    setRemotePlaceOptions([]);
    setErrorMsg(null);
  };

  const handleDistrictSelect = (opt: AutocompleteOption) => {
    setDistrictInput(opt.label);
    const entry =
      adminHierarchy?.districts.find((d) => matchesDistrictName(d, opt.label)) ?? null;
    setSelectedDistrictEntry(entry);
    // Reset child Mandal and Village fields whenever District changes
    setMandalInput('');
    setSelectedMandalEntry(null);
    setVillageInput('');
    setSelectedVillageOpt(null);
    setRemotePlaceOptions([]);
    setErrorMsg(null);
  };

  const handleMandalChange = (val: string) => {
    setMandalInput(val);
    setSelectedMandalEntry(null);
    // Reset child Village field whenever parent Mandal changes
    setVillageInput('');
    setSelectedVillageOpt(null);
    setRemotePlaceOptions([]);
    setErrorMsg(null);
  };

  const handleMandalSelect = (opt: AutocompleteOption) => {
    setMandalInput(opt.label);
    const entry =
      activeDistrictEntry?.mandals.find(
        (m) => normalizeSearchText(m.name) === normalizeSearchText(opt.label)
      ) ?? null;
    setSelectedMandalEntry(entry);
    // Reset child Village field whenever Mandal changes
    setVillageInput('');
    setSelectedVillageOpt(null);
    setRemotePlaceOptions([]);
    setErrorMsg(null);
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);

    if (!adminHierarchy && !staticData) {
      setErrorMsg('Location directory is still loading. Please try again.');
      return;
    }

    const chosenDistrictOpt =
      activeDistrictEntry
        ? {
            label: activeDistrictEntry.name,
            lgd: activeDistrictEntry.lgd,
            latitude: activeDistrictEntry.lat,
            longitude: activeDistrictEntry.lon,
          }
        : districtOptions.find(
            (d) =>
              normalizeSearchText(d.label) === normalizeSearchText(districtInput) ||
              (d.aliases?.some((a) => normalizeSearchText(a) === normalizeSearchText(districtInput)) ?? false)
          ) ?? null;

    if (!chosenDistrictOpt) {
      setErrorMsg('Please select a valid district in Telangana.');
      return;
    }

    // Validate Mandal belongs to selected District
    const trimmedMandal = mandalInput.trim();
    if (!trimmedMandal) {
      setErrorMsg(`Please select a mandal in ${chosenDistrictOpt.label}.`);
      return;
    }
    if (!activeMandalEntry) {
      setErrorMsg(
        `Please select a valid mandal in ${chosenDistrictOpt.label} from the suggestions.`
      );
      return;
    }

    // Validate Village / Place belongs to selected Mandal
    const trimmedVillage = villageInput.trim();
    if (!trimmedVillage) {
      setErrorMsg(`Please select a village or place in ${activeMandalEntry.name} mandal.`);
      return;
    }

    const matchedVillage =
      selectedVillageOpt ??
      combinedVillageOptions.find(
        (v) => normalizeSearchText(v.label) === normalizeSearchText(trimmedVillage)
      ) ??
      null;

    if (!matchedVillage) {
      setErrorMsg(
        `Please select a valid village or place in ${activeMandalEntry.name} mandal from the suggestions.`
      );
      return;
    }

    const mandalName = activeMandalEntry.name;
    const targetLat = matchedVillage.latitude;
    const targetLon = matchedVillage.longitude;
    const targetLabel = matchedVillage.label;
    const addressDetail = `${matchedVillage.label}, ${mandalName}, ${chosenDistrictOpt.label}, Telangana`;

    const resolved = staticData
      ? resolveSelectedLocation(
          targetLat,
          targetLon,
          'search',
          staticData,
          targetLabel,
          addressDetail
        )
      : {
          latitude: Number(targetLat.toFixed(5)),
          longitude: Number(targetLon.toFixed(5)),
          place_name: targetLabel,
          address_detail: addressDetail,
          district: chosenDistrictOpt.label,
          d_code_lgd: chosenDistrictOpt.lgd ?? null,
          nearest_tehsil_context: mandalName,
          nearest_river_context: null,
          selection_method: 'search' as const,
          inside_telangana_boundary: true,
          precision_note: matchedVillage.hasExactCoords
            ? 'Resolved via Telangana LGD hierarchy and village coordinates.'
            : 'Resolved via verified Telangana LGD hierarchy and mandal centroid.',
        };

    // Preserve verified official District and Mandal identity even near district borders
    resolved.district = chosenDistrictOpt.label;
    if (chosenDistrictOpt.lgd) {
      resolved.d_code_lgd = chosenDistrictOpt.lgd;
    }
    resolved.nearest_tehsil_context = mandalName;

    setSelectedLocation(resolved);
    navigate('/dashboard');
  };

  const shouldReduceMotion = useReducedMotion();
  const CONTROLLED_SPRING = SPATIAL_SPRING;
  const GLASS_CARD_CLASS =
    'pointer-events-auto relative w-[92%] sm:w-[78%] md:w-[44%] lg:w-[42%] rounded-2xl border border-white/25 bg-[#050a18]/90 p-4 shadow-[0_20px_50px_rgba(0,0,0,0.85),inset_0_1px_0_rgba(255,255,255,0.1)] backdrop-blur-2xl transition-colors duration-200 hover:border-white/45 hover:shadow-[0_24px_55px_rgba(0,217,255,0.16)] focus-within:z-50 focus-within:border-[#00D9FF]/60';

  return (
    <div
      className="relative h-full w-full overflow-x-hidden overflow-y-auto bg-[#020308] text-white"
      style={{ perspective: '1200px' }}
    >
      {/* Realistic 3D Watershed & Glowing Water-Stream Navigation Map Background */}
      <Navigation3DMap
        districts={staticData?.districts ?? null}
        stations={staticData?.stations ?? null}
        focusTarget={mapFocusTarget}
        selectedCoords={mapSelectedCoords}
        onCurrentLocation={handleCurrentLocation}
      />

      {/* Subtle blue-violet halo & atmospheric particles */}
      <FloatingAtmosphere variant="minimal" showEclipseRing />

      <LayoutGroup>
        <div className="pointer-events-none relative z-10 mx-auto flex min-h-full max-w-5xl flex-col justify-center px-5 pb-8 pt-16 sm:px-8 sm:pt-10 lg:py-8">
          {/* 1. Futuristic Top Heading with Staggered Per-Letter Animation */}
          <motion.header
            layout="position"
            transition={CONTROLLED_SPRING}
            className="pointer-events-auto mx-auto mb-6 w-fit max-w-full rounded-3xl bg-[#020308]/72 px-6 py-3 text-center shadow-[0_12px_36px_rgba(0,0,0,0.72)] backdrop-blur-md sm:mb-8"
          >
          <motion.h1
            aria-label="SELECT YOUR LOCATION"
            initial="hidden"
            animate="visible"
            variants={{
              hidden: {},
              visible: {
                transition: { staggerChildren: shouldReduceMotion ? 0 : 0.035 },
              },
            }}
            className="flex flex-wrap items-center justify-center gap-x-4 gap-y-2 text-2xl font-bold uppercase tracking-[0.14em] sm:text-3xl lg:text-[2.35rem]"
          >
            {HEADING_WORDS.map((word) => (
              <span key={word.text} className="inline-flex">
                {word.text.split('').map((char, cIdx) => {
                  const isGlow = word.accent || word.glowIndices.includes(cIdx);
                  return (
                    <motion.span
                      key={`${word.text}-${cIdx}`}
                      aria-hidden="true"
                      variants={{
                        hidden: shouldReduceMotion
                          ? { opacity: 0 }
                          : { opacity: 0, y: 18, rotateX: 38, scale: 0.9 },
                        visible: {
                          opacity: 1,
                          y: 0,
                          rotateX: 0,
                          scale: 1,
                          transition: { type: 'spring', stiffness: 210, damping: 22 },
                        },
                      }}
                      className={`inline-block ${
                        word.accent ? 'text-[#00D9FF]' : 'text-[#F4FAFF]'
                      } ${isGlow ? 'drop-shadow-[0_2px_16px_rgba(0,217,255,0.6)]' : 'drop-shadow-[0_2px_12px_rgba(0,0,0,0.95)]'}`}
                    >
                      {char}
                    </motion.span>
                  );
                })}
              </span>
            ))}
          </motion.h1>

          <motion.p
            initial={{ opacity: 0, y: shouldReduceMotion ? 0 : 10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.45, delay: shouldReduceMotion ? 0 : 0.45 }}
            className="mx-auto mt-3 max-w-lg text-sm font-medium text-[#F4FAFF] drop-shadow-[0_2px_10px_rgba(0,0,0,0.95)] sm:text-base"
          >
            Choose a Telangana district, mandal, or village to explore local environmental conditions.
          </motion.p>
          </motion.header>

        {/* Center 3D Glassmorphic Diagonal Zigzag Form Area */}
        <motion.form
          layout="position"
          transition={CONTROLLED_SPRING}
          onSubmit={handleSubmit}
          noValidate
          className="pointer-events-none w-full pb-2"
        >
          <div
            className="mx-auto flex w-full max-w-4xl flex-col gap-5 sm:gap-6 md:gap-7"
            style={{ transformStyle: 'preserve-3d' }}
          >
            {/* 1. District — LEFT side */}
            <motion.div
              key="step-district"
              layout="position"
              initial={
                shouldReduceMotion
                  ? { opacity: 0 }
                  : { opacity: 0, x: 72, y: -16, rotateY: -16, rotateZ: 1.5 }
              }
              animate={{ opacity: 1, x: 0, y: 0, rotateY: 0, rotateZ: 0 }}
              transition={CONTROLLED_SPRING}
              whileHover={shouldReduceMotion ? undefined : { y: -3 }}
              style={{ transformStyle: 'preserve-3d' }}
              className={`${GLASS_CARD_CLASS} z-30 self-start`}
            >
              <AutocompleteField
                id="district-select"
                label="District"
                placeholder="Select a district"
                value={districtInput}
                options={districtOptions}
                minCharsToShow={0}
                maxItems={40}
                selectedLabel={activeDistrictEntry?.name ?? null}
                emptyMessage="No matching Telangana district found."
                onInputChange={handleDistrictChange}
                onSelect={handleDistrictSelect}
                onClear={() => handleDistrictChange('')}
              />
            </motion.div>

            <AnimatePresence>
              {/* 2. Mandal — RIGHT side, significantly lower than District */}
              {isDistrictValid && (
                <motion.div
                  key="step-mandal"
                  layout="position"
                  initial={
                    shouldReduceMotion
                      ? { opacity: 0 }
                      : { opacity: 0, x: 72, y: -14, rotateY: -14, rotateZ: 1.5 }
                  }
                  animate={{ opacity: 1, x: 0, y: 0, rotateY: 0, rotateZ: 0 }}
                  exit={{ opacity: 0, x: 24, transition: { duration: 0.15 } }}
                  transition={CONTROLLED_SPRING}
                  whileHover={shouldReduceMotion ? undefined : { y: -3 }}
                  style={{ transformStyle: 'preserve-3d' }}
                  className={`${GLASS_CARD_CLASS} z-20 self-end`}
                >
                  <AutocompleteField
                    id="mandal-select"
                    label="Mandal"
                    placeholder="Select or type mandal"
                    value={mandalInput}
                    options={mandalOptions}
                    minCharsToShow={0}
                    maxItems={35}
                    selectedLabel={activeMandalEntry?.name ?? null}
                    emptyMessage="No matching mandal found in this district."
                    onInputChange={handleMandalChange}
                    onSelect={handleMandalSelect}
                    onClear={() => handleMandalChange('')}
                  />
                </motion.div>
              )}

              {/* 3. Place / Village — LEFT side, significantly lower than Mandal */}
              {isMandalValid && (
                <motion.div
                  key="step-village"
                  layout="position"
                  initial={
                    shouldReduceMotion
                      ? { opacity: 0 }
                      : { opacity: 0, y: 52, rotateX: 14, scale: 0.96 }
                  }
                  animate={{ opacity: 1, y: 0, rotateX: 0, scale: 1 }}
                  exit={{ opacity: 0, y: 18, transition: { duration: 0.15 } }}
                  transition={CONTROLLED_SPRING}
                  whileHover={shouldReduceMotion ? undefined : { y: -3 }}
                  style={{ transformStyle: 'preserve-3d' }}
                  className={`${GLASS_CARD_CLASS} z-10 self-start`}
                >
                  <AutocompleteField
                    id="place-select"
                    label="Place / Village"
                    placeholder="Select or type place / village"
                    value={villageInput}
                    options={combinedVillageOptions}
                    minCharsToShow={0}
                    maxItems={25}
                    selectedLabel={selectedVillageOpt?.label ?? null}
                    emptyMessage="No matching village or place found in this mandal."
                    onInputChange={(val) => {
                      setVillageInput(val);
                      setSelectedVillageOpt(null);
                      setErrorMsg(null);
                    }}
                    onSelect={(opt) => {
                      setVillageInput(opt.label);
                      setSelectedVillageOpt(opt);
                      setErrorMsg(null);
                    }}
                    onClear={() => {
                      setVillageInput('');
                      setSelectedVillageOpt(null);
                      setRemotePlaceOptions([]);
                      setErrorMsg(null);
                    }}
                  />
                </motion.div>
              )}
            </AnimatePresence>
          </div>

          {(errorMsg || directoryError) && (
            <div
              role="alert"
              className="pointer-events-auto mt-8 flex flex-col items-center gap-3 text-center text-sm font-medium text-amber-300"
            >
              <p>{directoryError || errorMsg}</p>
              {directoryError && (
                <button
                  type="button"
                  onClick={loadDirectories}
                  className="rounded-full border border-white/30 bg-white/10 px-4 py-1.5 text-xs font-semibold text-white transition hover:border-white/60 hover:bg-white/20"
                >
                  Retry
                </button>
              )}
            </div>
          )}

          {directoryLoading && !adminHierarchy && !directoryError && (
            <p className="mt-5 text-center text-xs font-medium text-slate-200 drop-shadow-[0_2px_8px_rgba(0,0,0,0.95)]">
              Loading Telangana district directory...
            </p>
          )}

          {/* 4. Explore Dashboard — CENTERED at the bottom, below all three fields */}
          <AnimatePresence>
            {isAllValid && (
              <motion.div
                key="step-explore-cta"
                layout="position"
                initial={
                  shouldReduceMotion
                    ? { opacity: 0 }
                    : { opacity: 0, y: -32, rotateX: -12, scale: 0.96 }
                }
                animate={{ opacity: 1, y: 0, rotateX: 0, scale: 1 }}
                exit={{ opacity: 0, y: -14, transition: { duration: 0.15 } }}
                transition={CONTROLLED_SPRING}
                className="mt-7 flex w-full justify-center sm:mt-8"
              >
                <motion.button
                  type="submit"
                  disabled={!isAllValid}
                  whileHover={shouldReduceMotion ? undefined : { scale: 1.025, y: -2 }}
                  whileTap={shouldReduceMotion ? undefined : { scale: 0.985 }}
                  className="pointer-events-auto inline-flex h-12 w-full max-w-sm items-center justify-center gap-2.5 rounded-full border border-white/80 bg-white px-8 text-base font-semibold tracking-wide text-[#020308] shadow-[0_0_28px_rgba(255,255,255,0.28)] transition hover:bg-indigo-50 hover:shadow-[0_0_38px_rgba(129,140,248,0.48)] focus:outline-none focus:ring-2 focus:ring-white/60 disabled:cursor-not-allowed disabled:opacity-45"
                >
                  Explore Dashboard
                  <ArrowRight className="h-4 w-4" />
                </motion.button>
              </motion.div>
            )}
          </AnimatePresence>
        </motion.form>
      </div>
      </LayoutGroup>
    </div>
  );
};
