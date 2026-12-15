import type { ChatMessage, LocationAnalysisResult, SelectedLocation } from '../types/api';
import { API_BASE_URL, fetchWithTimeout } from './api';

export interface ChatRequestContext {
  location: SelectedLocation | null;
  analysis: LocationAnalysisResult | null;
}

export async function sendChatQuery(
  message: string,
  history: ChatMessage[],
  ctx: ChatRequestContext
): Promise<ChatMessage> {
  const trimmed = message.trim();
  if (!trimmed) {
    throw new Error('Please enter a question before sending.');
  }

  try {
    const res = await fetchWithTimeout(
      `${API_BASE_URL}/api/chat`,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          message: trimmed,
          history: history.slice(-8).map((m) => ({ role: m.role, content: m.content })),
          session_context: {
            district: ctx.location?.district ?? null,
            place_name: ctx.location?.place_name ?? null,
            coordinates: ctx.location ? [ctx.location.latitude, ctx.location.longitude] : null,
          },
        }),
      },
      2200
    );
    if (res.ok) {
      const data = (await res.json()) as { reply: string; citations?: string[]; mode?: string };
      return {
        id: crypto.randomUUID(),
        role: 'assistant',
        content: data.reply,
        timestamp: new Date().toISOString(),
        mode: data.mode === 'llm_grounded' ? 'backend_llm' : 'deterministic_grounded_fallback',
        citations: data.citations ?? ['RescueNet Information Service'],
      };
    }
  } catch {
    // Fall back cleanly without exposing internal API details
  }

  return generateDeterministicGroundedReply(trimmed, ctx);
}

export function generateDeterministicGroundedReply(question: string, ctx: ChatRequestContext): ChatMessage {
  const q = question.toLowerCase();
  const loc = ctx.location;
  const an = ctx.analysis;
  const areaName = loc?.place_name || loc?.district || 'your selected area';

  if (q.includes('safe') || q.includes('heavy rain') || q.includes('do during') || q.includes('prepare')) {
    return {
      id: crypto.randomUUID(),
      role: 'assistant',
      content:
        `During heavy rainfall or possible waterlogging in ${areaName}:\n\n` +
        '• Never walk or drive through flooded roads or overflowing causeways.\n' +
        '• Stay away from open drains, downed power lines, and riverbanks.\n' +
        '• Keep drinking water, medicines, torchlights, a charged phone, and sealed documents ready.\n' +
        '• For urgent help, call Telangana District Control (1077) or Emergency Helpline (112).',
      timestamp: new Date().toISOString(),
      mode: 'deterministic_grounded_fallback',
      citations: ['Official Public Flood Safety Guidance'],
    };
  }

  if (q.includes('water') || q.includes('level') || q.includes('river')) {
    if (an) {
      return {
        id: crypto.randomUUID(),
        role: 'assistant',
        content:
          `${an.waterLevel.plainSummary}\n\n` +
          `Important to know: This measurement comes from archived station records (not a live sensor feed), and local danger levels are not connected for this gauge yet. Always rely on official Telangana & CWC advisories for active flood warnings.`,
        timestamp: new Date().toISOString(),
        mode: 'deterministic_grounded_fallback',
        citations: ['Nearby River Station Record'],
      };
    }
    return {
      id: crypto.randomUUID(),
      role: 'assistant',
      content:
        'Please select a location on the map first so I can look up the nearest river monitoring station and explain its latest available reading in simple terms.',
      timestamp: new Date().toISOString(),
      mode: 'deterministic_grounded_fallback',
      citations: ['RescueNet Location Context'],
    };
  }

  if (q.includes('historic') || q.includes('mapped') || q.includes('flooding been') || q.includes('past')) {
    if (an) {
      return {
        id: crypto.randomUUID(),
        role: 'assistant',
        content: `${an.historicalFlood.plainSummary}\n\n${an.historicalFlood.limitationNote}`,
        timestamp: new Date().toISOString(),
        mode: 'deterministic_grounded_fallback',
        citations: ['Historical Inundation Maps (1998–2022)'],
      };
    }
    return {
      id: crypto.randomUUID(),
      role: 'assistant',
      content:
        'Select your location on the map to check whether historical flood maps from 1998–2022 show past inundation near your area.',
      timestamp: new Date().toISOString(),
      mode: 'deterministic_grounded_fallback',
      citations: ['Historical Inundation Archive'],
    };
  }

  if (q.includes('affected') || q.includes('happening') || q.includes('rain') || q.includes('area')) {
    if (an) {
      return {
        id: crypto.randomUUID(),
        role: 'assistant',
        content:
          `Here is what is available for ${areaName}${loc?.district ? ` (${loc.district} district)` : ''}:\n\n` +
          `• **Current Flood Warnings:** ${an.floodRiskStatus.message} Live emergency feeds are not connected.\n` +
          `• **Rainfall Record:** ${an.rainfall.plainSummary}\n` +
          `• **River Water Level:** ${an.waterLevel.plainSummary}\n` +
          `• **Past Flood Maps:** ${an.historicalFlood.plainSummary}`,
        timestamp: new Date().toISOString(),
        mode: 'deterministic_grounded_fallback',
        citations: ['Archived Station Records', 'Historical Flood Maps (1998–2022)'],
      };
    }
  }

  return {
    id: crypto.randomUUID(),
    role: 'assistant',
    content: loc
      ? `I have ${areaName} selected. You can ask: "Is my area affected?", "What does this water-level reading mean?", "Has flooding been historically mapped here?", or "How can I stay safe?"`
      : 'Welcome! First pick a location using "Select Your Location", and I will explain nearby rainfall, river levels, historical flood maps, and safety advice in simple English.',
    timestamp: new Date().toISOString(),
    mode: 'deterministic_grounded_fallback',
    citations: ['RescueNet Information Guide'],
  };
}
