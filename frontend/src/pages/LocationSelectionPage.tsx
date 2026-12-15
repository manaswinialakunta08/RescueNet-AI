import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { AnimatePresence, motion, useReducedMotion } from 'framer-motion';
import {
  ArrowRight,
  Check,
  ChevronDown,
  Compass,
  Loader2,
  MapPin,
  RefreshCw,
  X,
} from 'lucide-react';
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
import { Navigation3DMap, type NavigationFocusTarget } from '../components/maps/Navigation3DMap';
import { SpatialCard } from '../components/motion/SpatialSurface';
import { pageRevealVariants, SMOOTH_EASE } from '../components/motion/spatialMotionPresets';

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
  stepNumber?: string;
  placeholder: string;
  value: string;
  options: AutocompleteOption[];
  minCharsToShow: number;
  maxItems?: number;
  selectedLabel?: string | null;
  helperBadge?: string | null;
  isSelected?: boolean;
  promptWhenShort?: string;
  emptyMessage: string;
  disabled?: boolean;
  onInputChange: (text: string) => void;
  onSelect: (opt: AutocompleteOption) => void;
  onClear: () => void;
}

const MAX_VISIBLE_SUGGESTIONS = 15;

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
  stepNumber,
  placeholder,
  value,
  options,
  minCharsToShow,
  maxItems = MAX_VISIBLE_SUGGESTIONS,
  selectedLabel = null,
  helperBadge = null,
  isSelected = false,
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
    <div ref={containerRef} className="relative flex flex-col focus-within:z-40">
      <div className="mb-1.5 flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          {stepNumber && (
            <span
              className={`inline-flex h-5 min-w-[20px] items-center justify-center rounded-md px-1.5 text-[11px] font-semibold transition-colors ${
                isSelected
                  ? 'bg-[#DCEFEB] text-[#347F76] ring-1 ring-[#347F76]/30'
                  : disabled
                    ? 'bg-[#F7F7F5] text-[#555555] ring-1 ring-[#E8E9E6]'
                    : 'bg-[#F7F7F5] text-[#347F76] ring-1 ring-[#E8E9E6]'
              }`}
            >
              {isSelected ? <Check className="h-3 w-3" /> : stepNumber}
            </span>
          )}
          <label
            htmlFor={id}
            className={`text-sm font-semibold tracking-normal transition-colors ${
              disabled ? 'text-[#555555]' : 'text-[#202020]'
            }`}
          >
            {label}
          </label>
        </div>

        {helperBadge && (
          <span
            className={`text-xs font-semibold ${
              isSelected ? 'text-[#347F76]' : 'text-[#555555]'
            }`}
          >
            {helperBadge}
          </span>
        )}
      </div>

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
          className={`h-11 w-full rounded-xl border pl-3.5 pr-14 text-sm font-medium transition-colors duration-150 focus:outline-none sm:text-[15px] ${
            disabled
              ? 'cursor-not-allowed border-[#E8E9E6] bg-[#F7F7F5] text-[#777777] placeholder-[#777777]'
              : isSelected
                ? 'border-[#347F76]/55 bg-[#DCEFEB]/35 text-[#202020] placeholder-[#686868] hover:border-[#347F76] focus:border-[#347F76] focus:ring-2 focus:ring-[#DCEFEB]'
                : 'border-[#E8E9E6] bg-white text-[#202020] placeholder-[#686868] hover:border-[#555555] focus:border-[#347F76] focus:ring-2 focus:ring-[#DCEFEB]'
          }`}
        />

        <div className="absolute inset-y-0 right-2.5 flex items-center gap-0.5">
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
              className="rounded-lg p-1.5 text-[#555555] transition hover:bg-[#F7F7F5] hover:text-[#202020]"
            >
              <X className="h-3.5 w-3.5" />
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
            className="rounded-lg p-1.5 text-[#555555] transition hover:text-[#347F76] disabled:text-[#777777]"
          >
            <ChevronDown
              className={`h-4 w-4 transition-transform duration-150 ${open ? 'rotate-180' : ''}`}
            />
          </button>
        </div>

        <AnimatePresence>
          {open && !disabled && (
            <motion.ul
              id={`${id}-listbox`}
              role="listbox"
              aria-label={label}
              initial={{ opacity: 0, y: -4 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -4 }}
              transition={{ duration: 0.14, ease: SMOOTH_EASE }}
              className="absolute left-0 right-0 top-full z-50 mt-1.5 max-h-60 w-full overflow-y-auto rounded-xl border border-[#E8E9E6] bg-white p-1.5 shadow-[0_12px_28px_rgba(32,32,32,0.09)]"
            >
              {needsMoreChars ? (
                <li className="px-3 py-2.5 text-xs font-medium text-[#555555] sm:text-sm">
                  {promptWhenShort || `Type at least ${minCharsToShow} letters to search.`}
                </li>
              ) : filtered.length > 0 ? (
                filtered.map((opt, idx) => {
                  const isItemSelected = normalizeSearchText(opt.label) === normalizeSearchText(value);
                  const isHighlighted = idx === activeIndex;
                  return (
                    <li
                      key={opt.id}
                      id={`${id}-option-${idx}`}
                      role="option"
                      aria-selected={isItemSelected || isHighlighted}
                    >
                      <button
                        type="button"
                        onClick={() => {
                          onSelect(opt);
                          setOpen(false);
                          setActiveIndex(-1);
                        }}
                        className={`flex w-full items-center justify-between gap-2 rounded-lg px-3 py-2.5 text-left text-sm transition-colors ${
                          isItemSelected
                            ? 'bg-[#DCEFEB] font-semibold text-[#347F76]'
                            : isHighlighted
                              ? 'bg-[#F7F7F5] font-semibold text-[#202020]'
                              : 'font-medium text-[#202020] hover:bg-[#F7F7F5]'
                        }`}
                      >
                        <span className="truncate font-semibold">{opt.label}</span>
                        {opt.meta && (
                          <span className="shrink-0 text-xs font-semibold text-[#347F76]">
                            {opt.meta}
                          </span>
                        )}
                      </button>
                    </li>
                  );
                })
              ) : (
                <li className="px-3 py-2.5 text-xs font-medium text-[#555555] sm:text-sm">
                  {emptyMessage}
                </li>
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

  const shouldReduceMotion = Boolean(useReducedMotion());
  const loadedDistrictCount = staticData?.districts.features.length ?? 0;
  const loadedStationCount = staticData
    ? staticData.stations.rainfall.length +
      staticData.stations.water_level.length +
      staticData.stations.discharge.length
    : 0;

  const activeLocationLabel = activeVillageOpt
    ? `${activeVillageOpt.label}, ${activeMandalEntry?.name}, ${activeDistrictEntry?.name}`
    : activeMandalEntry
      ? `${activeMandalEntry.name} Mandal, ${activeDistrictEntry?.name}`
      : activeDistrictEntry
        ? `${activeDistrictEntry.name} District, Telangana`
        : 'Telangana State Overview';

  return (
    <div className="relative h-full w-full overflow-x-hidden overflow-y-auto bg-[#F7F7F5] text-[#202020]">
      <div className="mx-auto flex min-h-full max-w-6xl flex-col justify-center px-4 pb-20 pt-6 sm:px-6 sm:py-8 lg:px-8">
        {/* Top Header */}
        <motion.header
          initial="hidden"
          animate="visible"
          variants={pageRevealVariants}
          className="mb-6 sm:mb-7"
        >
          <div className="inline-flex items-center gap-2 rounded-full border border-[#E8E9E6] bg-white px-3 py-1 text-xs font-semibold text-[#347F76] shadow-sm">
            <MapPin className="h-3.5 w-3.5 text-[#347F76]" />
            <span>Telangana Environmental &amp; Flood Monitoring</span>
          </div>
          <h1 className="mt-2.5 font-serif text-2xl font-bold leading-[1.08] tracking-[-0.03em] text-[#202020] sm:text-3xl">
            Select Your Location
          </h1>
          <p className="mt-1.5 max-w-2xl text-sm font-medium leading-relaxed text-[#454545] sm:text-[15px]">
            Choose a district, mandal, and village or place to explore local environmental conditions and flood data.
          </p>
        </motion.header>

        {/* Balanced Two-Column Workspace */}
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12 lg:items-stretch">
          {/* Left Panel: Structured Location Selection Form */}
          <SpatialCard
            revealMode="mount"
            floatSeed={1}
            floatAmplitude={3.2}
            tiltDegrees={0}
            wrapperClassName="relative z-20 h-full focus-within:z-50 lg:col-span-6"
            className="h-full rounded-2xl border border-[#E8E9E6] bg-white p-5 shadow-[0_1px_2px_rgba(32,32,32,0.03)] transition-colors duration-200 hover:border-[#347F76]/35 sm:p-6"
          >
          <form
            onSubmit={handleSubmit}
            noValidate
            className="flex h-full flex-col justify-between"
          >
            <div>
              <div className="mb-5 flex flex-wrap items-center justify-between gap-2 border-b border-[#E8E9E6] pb-4">
                <div>
                  <h2 className="font-subheading font-sans text-base font-semibold text-[#202020]">
                    Administrative Selection
                  </h2>
                  <p className="mt-0.5 text-xs font-medium text-[#555555]">
                    Select sequentially from district to local village or place.
                  </p>
                </div>
                {districtOptions.length > 0 && (
                  <span className="rounded-lg border border-[#DCEFEB] bg-[#DCEFEB]/70 px-2.5 py-1 text-xs font-semibold text-[#347F76]">
                    {districtOptions.length} Districts
                  </span>
                )}
              </div>

              {directoryLoading && !adminHierarchy && !directoryError && (
                <div
                  role="status"
                  className="mb-4 flex items-center gap-2.5 rounded-xl border border-[#E8E9E6] bg-[#F7F7F5] px-3.5 py-2.5 text-xs font-medium text-[#202020]"
                >
                  <Loader2 className={`h-4 w-4 shrink-0 text-[#347F76] ${shouldReduceMotion ? '' : 'animate-spin'}`} />
                  <span>Loading Telangana district and mandal directory...</span>
                </div>
              )}

              {(errorMsg || directoryError) && (
                <div
                  role="alert"
                  className="mb-4 flex flex-col gap-2.5 rounded-xl border border-amber-200 bg-amber-50 px-3.5 py-3 text-xs font-medium text-amber-900 sm:flex-row sm:items-center sm:justify-between"
                >
                  <p className="leading-relaxed">{directoryError || errorMsg}</p>
                  {directoryError && (
                    <button
                      type="button"
                      onClick={loadDirectories}
                      className="inline-flex shrink-0 items-center justify-center gap-1.5 rounded-lg border border-amber-300 bg-white px-3 py-1.5 text-xs font-semibold text-amber-900 transition hover:bg-amber-100"
                    >
                      <RefreshCw className="h-3.5 w-3.5" />
                      Retry
                    </button>
                  )}
                </div>
              )}

              <div className="space-y-4">
                <AutocompleteField
                  id="district-select"
                  label="District"
                  stepNumber="01"
                  placeholder="Search or select a district"
                  value={districtInput}
                  options={districtOptions}
                  minCharsToShow={0}
                  maxItems={40}
                  selectedLabel={activeDistrictEntry?.name ?? null}
                  isSelected={isDistrictValid}
                  helperBadge={
                    isDistrictValid
                      ? activeDistrictEntry?.name
                      : districtOptions.length > 0
                        ? `${districtOptions.length} available`
                        : directoryLoading
                          ? 'Loading...'
                          : null
                  }
                  emptyMessage={
                    directoryLoading && districtOptions.length === 0
                      ? 'Loading Telangana districts...'
                      : 'No matching Telangana district found.'
                  }
                  onInputChange={handleDistrictChange}
                  onSelect={handleDistrictSelect}
                  onClear={() => handleDistrictChange('')}
                />

                <AutocompleteField
                  id="mandal-select"
                  label="Mandal"
                  stepNumber="02"
                  placeholder={
                    isDistrictValid
                      ? `Search or select a mandal in ${activeDistrictEntry?.name}`
                      : 'Select a district first'
                  }
                  value={mandalInput}
                  options={mandalOptions}
                  minCharsToShow={0}
                  maxItems={35}
                  selectedLabel={activeMandalEntry?.name ?? null}
                  isSelected={isMandalValid}
                  helperBadge={
                    isMandalValid
                      ? activeMandalEntry?.name
                      : isDistrictValid
                        ? `${mandalOptions.length} mandals`
                        : 'Waiting for district'
                  }
                  disabled={!isDistrictValid}
                  emptyMessage="No matching mandal found in this district."
                  onInputChange={handleMandalChange}
                  onSelect={handleMandalSelect}
                  onClear={() => handleMandalChange('')}
                />

                <AutocompleteField
                  id="place-select"
                  label="Place / Village"
                  stepNumber="03"
                  placeholder={
                    isMandalValid
                      ? `Search or select a place in ${activeMandalEntry?.name}`
                      : 'Select a mandal first'
                  }
                  value={villageInput}
                  options={combinedVillageOptions}
                  minCharsToShow={0}
                  maxItems={25}
                  selectedLabel={activeVillageOpt?.label ?? null}
                  isSelected={isAllValid}
                  helperBadge={
                    isAllValid
                      ? activeVillageOpt?.label
                      : isMandalValid
                        ? `${localVillageOptions.length} places`
                        : 'Waiting for mandal'
                  }
                  disabled={!isMandalValid}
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
              </div>

              {/* Clear Selected Location Summary Strip */}
              <div className="mt-5 rounded-xl border border-[#E8E9E6] bg-[#F7F7F5] p-3">
                <p className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-[#555555]">
                  Selected Location Summary
                </p>
                <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
                  <div className="rounded-lg border border-[#E8E9E6] bg-white px-2.5 py-2">
                    <span className="block text-[11px] font-semibold text-[#555555]">District</span>
                    <span
                      className={`mt-0.5 block truncate text-xs font-semibold ${
                        activeDistrictEntry ? 'text-[#347F76]' : 'text-[#777777]'
                      }`}
                    >
                      {activeDistrictEntry?.name ?? 'Not selected'}
                    </span>
                  </div>
                  <div className="rounded-lg border border-[#E8E9E6] bg-white px-2.5 py-2">
                    <span className="block text-[11px] font-semibold text-[#555555]">Mandal</span>
                    <span
                      className={`mt-0.5 block truncate text-xs font-semibold ${
                        activeMandalEntry ? 'text-[#347F76]' : 'text-[#777777]'
                      }`}
                    >
                      {activeMandalEntry?.name ?? 'Not selected'}
                    </span>
                  </div>
                  <div className="rounded-lg border border-[#E8E9E6] bg-white px-2.5 py-2">
                    <span className="block text-[11px] font-semibold text-[#555555]">Place / Village</span>
                    <span
                      className={`mt-0.5 block truncate text-xs font-semibold ${
                        activeVillageOpt ? 'text-[#347F76]' : 'text-[#777777]'
                      }`}
                    >
                      {activeVillageOpt?.label ?? 'Not selected'}
                    </span>
                  </div>
                </div>
              </div>
            </div>

            {/* Action Bar */}
            <div className="mt-5 flex flex-col gap-3 border-t border-[#E8E9E6] pt-4 sm:flex-row sm:items-center sm:justify-between">
              <p className="text-xs font-medium text-[#555555]">
                {isAllValid
                  ? 'Location verified. Continue to open the environmental dashboard.'
                  : 'Complete all three fields to continue.'}
              </p>
              <button
                type="submit"
                disabled={!isAllValid}
                className="inline-flex h-11 w-full shrink-0 items-center justify-center gap-2 rounded-xl bg-[#347F76] px-6 text-sm font-semibold text-white shadow-sm transition duration-150 hover:bg-[#2B6B63] focus:outline-none focus:ring-2 focus:ring-[#DCEFEB] disabled:cursor-not-allowed disabled:bg-[#E8E9E6] disabled:text-[#777777] disabled:shadow-none sm:w-auto"
              >
                Continue
                <ArrowRight className="h-4 w-4" />
              </button>
            </div>
          </form>
          </SpatialCard>

          {/* Right Panel: Balanced Geographical Map Preview */}
          <SpatialCard
            revealMode="mount"
            floatSeed={4}
            floatAmplitude={3.2}
            tiltDegrees={1.2}
            wrapperClassName="relative z-10 h-full lg:col-span-6"
            className="h-full overflow-hidden rounded-2xl border border-[#E8E9E6] bg-white shadow-[0_1px_2px_rgba(32,32,32,0.03)] transition-colors duration-200 hover:border-[#347F76]/35"
          >
          <section
            aria-label="Telangana geographical map preview"
            className="flex h-full flex-col"
          >
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#E8E9E6] px-4 py-3 sm:px-5">
              <div className="flex items-center gap-2.5">
                <span className="flex h-8 w-8 items-center justify-center rounded-lg border border-[#E8E9E6] bg-[#F7F7F5] text-[#347F76]">
                  <Compass className="h-4 w-4" />
                </span>
                <div>
                  <h2 className="font-subheading font-sans text-sm font-semibold text-[#202020]">
                    Geographical Preview
                  </h2>
                  <p className="text-xs font-medium text-[#555555]">
                    Telangana Basin &amp; Administrative View
                  </p>
                </div>
              </div>

              <span className="rounded-lg border border-[#DCEFEB] bg-[#DCEFEB]/70 px-2.5 py-1 text-xs font-semibold text-[#347F76]">
                {loadedStationCount > 0
                  ? `${loadedStationCount} Stations`
                  : loadedDistrictCount > 0
                    ? `${loadedDistrictCount} Districts`
                    : 'Preview Mode'}
              </span>
            </div>

            <div className="relative h-[280px] w-full flex-1 bg-[#F7F7F5] sm:h-[340px] lg:min-h-[390px]">
              <Navigation3DMap
                contained
                districts={staticData?.districts ?? null}
                stations={staticData?.stations ?? null}
                focusTarget={mapFocusTarget}
                selectedCoords={mapSelectedCoords}
                onCurrentLocation={handleCurrentLocation}
              />
            </div>

            <div className="flex flex-wrap items-center justify-between gap-2 border-t border-[#E8E9E6] bg-[#F7F7F5] px-4 py-3 text-xs sm:px-5">
              <div className="flex min-w-0 items-center gap-2 text-[#202020]">
                <MapPin className="h-3.5 w-3.5 shrink-0 text-[#347F76]" />
                <span className="truncate font-semibold">{activeLocationLabel}</span>
              </div>
              <span className="shrink-0 font-semibold tabular-nums text-[#347F76]">
                {mapSelectedCoords
                  ? `${mapSelectedCoords.lat.toFixed(4)}° N, ${mapSelectedCoords.lon.toFixed(4)}° E`
                  : 'Select a location to center'}
              </span>
            </div>
          </section>
          </SpatialCard>
        </div>
      </div>
    </div>
  );
};
