"use client";

import { useEffect, useState } from "react";
import { Building2, Cpu, Navigation, Radio, Thermometer } from "lucide-react";
import { apiFetch } from "@/lib/api";

interface TwinRoom {
  id: number;
  room_code: string;
  name: string;
  building: string;
  floor: number;
  room_type: string;
  capacity: number;
  is_available: boolean;
  map_x: number;
  map_y: number;
  activity_status: string;
  last_activity_at: string | null;
  devices: { device_uid: string; status: string; rfid_reader_status: string; pir_sensor_status: string }[];
  energy: { kwh_consumed: number; idle_waste_kwh: number; hvac_state: string } | null;
}

interface TwinData {
  measurement_policy: string;
  rooms: TwinRoom[];
}

export function DigitalTwinPanel() {
  const [twin, setTwin] = useState<TwinData | null>(null);
  const [floorFilter, setFloorFilter] = useState<number | "all">("all");
  const [selectedRoom, setSelectedRoom] = useState<TwinRoom | null>(null);
  const [fromRoom, setFromRoom] = useState("");
  const [toRoom, setToRoom] = useState("");
  const [navResult, setNavResult] = useState<{ estimated_walk_minutes: number; steps: string[] } | null>(null);

  useEffect(() => {
    apiFetch<TwinData>("/api/campus/digital-twin")
      .then((d) => {
        setTwin(d);
        if (d.rooms.length >= 2) {
          setFromRoom(d.rooms[0].room_code);
          setToRoom(d.rooms[d.rooms.length - 1].room_code);
          setSelectedRoom(d.rooms[0]);
        }
      })
      .catch(() => {});
  }, []);

  const handleNavigate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!fromRoom || !toRoom) return;
    const res = await apiFetch<{ estimated_walk_minutes: number; steps: string[] }>(
      `/api/campus/navigation?from_room=${encodeURIComponent(fromRoom)}&to_room=${encodeURIComponent(toRoom)}`
    );
    setNavResult(res);
  };

  if (!twin) {
    return <div className="glass-card p-6 text-sm text-[var(--text-muted)]">Loading Digital Twin campus telemetry...</div>;
  }

  const visibleRooms = floorFilter === "all" ? twin.rooms : twin.rooms.filter((r) => r.floor === floorFilter);
  const floors = Array.from(new Set(twin.rooms.map((r) => r.floor))).sort();

  return (
    <div className="space-y-5">
      <div className="glass-card p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-lg font-bold flex items-center gap-2">
              <Building2 className="h-5 w-5 text-[#8B5CF6]" aria-hidden="true" />
              Interactive Digital Twin Campus Map
            </h2>
            <p className="text-xs text-[var(--text-muted)]">{twin.measurement_policy}</p>
          </div>
          <div className="flex items-center gap-1.5" role="group" aria-label="Floor filter">
            <button
              type="button"
              onClick={() => setFloorFilter("all")}
              className={`rounded-xl px-3 py-1.5 text-xs font-semibold ${
                floorFilter === "all" ? "bg-[#6D28D9] text-white" : "bg-[var(--bg-lavender)]"
              }`}
            >
              All Floors
            </button>
            {floors.map((f) => (
              <button
                key={f}
                type="button"
                onClick={() => setFloorFilter(f)}
                className={`rounded-xl px-3 py-1.5 text-xs font-semibold ${
                  floorFilter === f ? "bg-[#6D28D9] text-white" : "bg-[var(--bg-lavender)]"
                }`}
              >
                Floor {f}
              </button>
            ))}
          </div>
        </div>

        <div className="grid gap-5 lg:grid-cols-12">
          {/* Interactive Spatial Map */}
          <div className="relative h-80 rounded-2xl border border-[var(--border-glass)] bg-gradient-to-br from-[#EDE9FE]/60 via-[#F8FAFC]/80 to-[#C4B5FD]/30 dark:from-[#18143B] dark:to-[#251F52] lg:col-span-7 overflow-hidden">
            <div className="absolute inset-0 opacity-20" style={{ backgroundImage: "radial-gradient(#8B5CF6 1px, transparent 1px)", backgroundSize: "20px 20px" }} />
            {visibleRooms.map((room) => {
              const active = room.activity_status === "activity_detected";
              const isSelected = selectedRoom?.id === room.id;
              return (
                <button
                  key={room.id}
                  type="button"
                  onClick={() => setSelectedRoom(room)}
                  style={{ left: `${Math.min(82, Math.max(8, room.map_x))}%`, top: `${Math.min(80, Math.max(12, room.map_y))}%` }}
                  className={`absolute -translate-x-1/2 -translate-y-1/2 rounded-2xl border px-3 py-2 text-left shadow-md transition ${
                    isSelected
                      ? "border-[#6D28D9] bg-[#6D28D9] text-white scale-105 z-10"
                      : "border-[var(--border-glass)] bg-[var(--bg-glass)] hover:border-[#8B5CF6]"
                  }`}
                >
                  <div className="flex items-center gap-1.5 text-xs font-bold">
                    <span
                      className={`h-2.5 w-2.5 rounded-full ${active ? "bg-[#10B981]" : "bg-[#94A3B8]"}`}
                      aria-hidden="true"
                    />
                    {room.building} ({room.room_code})
                  </div>
                  <p className={`text-[10px] ${isSelected ? "text-purple-100" : "text-[var(--text-muted)]"}`}>
                    Fl.{room.floor} &bull; {active ? "Motion Activity" : "Idle"}
                  </p>
                </button>
              );
            })}
          </div>

          {/* Room Inspector */}
          <div className="rounded-2xl border border-[var(--border-glass)] bg-[var(--bg-secondary)]/75 p-4 lg:col-span-5 space-y-3">
            {selectedRoom ? (
              <>
                <div className="flex items-center justify-between">
                  <div>
                    <p className="text-xs font-bold uppercase text-[#6D28D9] dark:text-[#C4B5FD]">
                      {selectedRoom.building} &bull; Floor {selectedRoom.floor}
                    </p>
                    <h3 className="text-base font-extrabold">{selectedRoom.name}</h3>
                  </div>
                  <span
                    className={`rounded-full px-2.5 py-1 text-xs font-semibold ${
                      selectedRoom.activity_status === "activity_detected"
                        ? "bg-[#10B981]/15 text-[#059669] dark:text-[#34D399]"
                        : "bg-slate-500/15 text-[var(--text-muted)]"
                    }`}
                  >
                    {selectedRoom.activity_status === "activity_detected" ? "PIR Activity Detected" : "Idle"}
                  </span>
                </div>
                <p className="text-xs text-[var(--text-muted)]">
                  Type: {selectedRoom.room_type} &bull; Capacity: {selectedRoom.capacity} seats &bull;{" "}
                  {selectedRoom.is_available ? "Available" : "Unavailable"}
                </p>

                <div className="space-y-2 pt-2 border-t border-[var(--border-glass)]">
                  <p className="text-xs font-bold flex items-center gap-1.5">
                    <Cpu className="h-3.5 w-3.5 text-[#8B5CF6]" aria-hidden="true" />
                    ESP32 Nodes ({selectedRoom.devices.length})
                  </p>
                  {selectedRoom.devices.length === 0 ? (
                    <p className="text-xs text-[var(--text-muted)]">No IoT nodes assigned.</p>
                  ) : (
                    selectedRoom.devices.map((d) => (
                      <div key={d.device_uid} className="flex items-center justify-between rounded-xl bg-[var(--bg-glass)] px-3 py-2 text-xs">
                        <span className="font-mono font-semibold">{d.device_uid}</span>
                        <span className="inline-flex items-center gap-1">
                          <Radio className={`h-3 w-3 ${d.status === "online" ? "text-[#10B981]" : "text-[#EF4444]"}`} aria-hidden="true" />
                          {d.status}
                        </span>
                      </div>
                    ))
                  )}
                </div>

                {selectedRoom.energy && (
                  <div className="rounded-xl bg-[var(--bg-lavender)]/60 p-3 text-xs flex items-center justify-between">
                    <span className="flex items-center gap-1.5 font-semibold">
                      <Thermometer className="h-3.5 w-3.5 text-[#6D28D9]" aria-hidden="true" />
                      HVAC: {selectedRoom.energy.hvac_state}
                    </span>
                    <span>
                      {selectedRoom.energy.kwh_consumed} kWh (idle waste {selectedRoom.energy.idle_waste_kwh} kWh)
                    </span>
                  </div>
                )}
              </>
            ) : (
              <p className="text-xs text-[var(--text-muted)]">Select a room pin on the map to inspect live sensors.</p>
            )}
          </div>
        </div>
      </div>

      {/* Indoor Campus Navigation */}
      <div className="glass-card p-5 space-y-4">
        <h3 className="text-base font-bold flex items-center gap-2">
          <Navigation className="h-4 w-4 text-[#8B5CF6]" aria-hidden="true" />
          Indoor Campus Navigation
        </h3>
        <form onSubmit={handleNavigate} className="grid gap-3 sm:grid-cols-3">
          <div>
            <label htmlFor="nav-from" className="mb-1 block text-xs font-semibold">From Room</label>
            <select id="nav-from" value={fromRoom} onChange={(e) => setFromRoom(e.target.value)} className="scip-input">
              {twin.rooms.map((r) => (
                <option key={r.id} value={r.room_code}>{r.room_code} - {r.name}</option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor="nav-to" className="mb-1 block text-xs font-semibold">Destination Room</label>
            <select id="nav-to" value={toRoom} onChange={(e) => setToRoom(e.target.value)} className="scip-input">
              {twin.rooms.map((r) => (
                <option key={r.id} value={r.room_code}>{r.room_code} - {r.name}</option>
              ))}
            </select>
          </div>
          <div className="flex items-end">
            <button
              type="submit"
              className="min-h-12 w-full rounded-xl bg-gradient-to-r from-[#8B5CF6] to-[#6D28D9] px-4 text-sm font-bold text-white"
            >
              Get Route
            </button>
          </div>
        </form>
        {navResult && (
          <div className="rounded-2xl bg-[var(--bg-lavender)]/60 p-4 text-sm space-y-2">
            <p className="font-bold text-[#6D28D9] dark:text-[#C4B5FD]">
              Estimated walk: {navResult.estimated_walk_minutes} min
            </p>
            <ol className="list-decimal pl-5 space-y-1 text-xs">
              {navResult.steps.map((s, idx) => (
                <li key={idx}>{s}</li>
              ))}
            </ol>
          </div>
        )}
      </div>
    </div>
  );
}
