"use client";

import { useState, useEffect, useCallback } from "react";
import { Card, CardHeader, CardContent } from "@/components/ui";
import { api } from "@/lib/api";
import type { TimeUtilizationBySource, TimeUtilizationBySourceItem } from "@/lib/types";

interface TimeUtilizationPieChartProps {
  period?: "weekly" | "monthly" | "all_time";
}

// Simple SVG Pie Chart component - proper implementation
function PieChart({ data, size = 160 }: { data: TimeUtilizationBySourceItem[]; size?: number }) {
  if (data.length === 0) {
    return (
      <div className="flex items-center justify-center" style={{ width: size, height: size }}>
        <div className="text-gray-400 text-sm">No data</div>
      </div>
    );
  }

  const center = size / 2;
  const radius = size / 2 - 4; // Leave some padding
  let cumulativeAngle = -90; // Start from top (12 o'clock)

  const segments = data.map((item, index) => {
    const angle = (item.percentage / 100) * 360;
    const startAngle = cumulativeAngle;
    const endAngle = cumulativeAngle + angle;
    cumulativeAngle = endAngle;

    // Convert angles to radians
    const startRad = (startAngle * Math.PI) / 180;
    const endRad = (endAngle * Math.PI) / 180;

    // Calculate arc points
    const x1 = center + radius * Math.cos(startRad);
    const y1 = center + radius * Math.sin(startRad);
    const x2 = center + radius * Math.cos(endRad);
    const y2 = center + radius * Math.sin(endRad);

    // Determine if arc should be large (> 180 degrees)
    const largeArc = angle > 180 ? 1 : 0;

    // Create path - pie slice from center
    const pathData = [
      `M ${center} ${center}`,
      `L ${x1} ${y1}`,
      `A ${radius} ${radius} 0 ${largeArc} 1 ${x2} ${y2}`,
      "Z",
    ].join(" ");

    return (
      <path
        key={index}
        d={pathData}
        fill={item.color}
        stroke="white"
        strokeWidth="2"
        className="transition-opacity hover:opacity-80 cursor-pointer"
      >
        <title>{`${item.source_label}: ${item.hours}h (${item.percentage}%)`}</title>
      </path>
    );
  });

  return (
    <svg width={size} height={size} className="drop-shadow-sm">
      {segments}
      {/* Center circle for donut effect */}
      <circle cx={center} cy={center} r={radius * 0.5} fill="white" />
    </svg>
  );
}

// Legend component
function Legend({ data }: { data: TimeUtilizationBySourceItem[] }) {
  return (
    <div className="space-y-2">
      {data.map((item, index) => (
        <div key={index} className="flex items-center justify-between text-sm gap-2">
          <div className="flex items-center gap-2 min-w-0">
            <div
              className="w-3 h-3 rounded-sm flex-shrink-0"
              style={{ backgroundColor: item.color }}
            />
            <span className="text-gray-700 truncate">{item.source_label}</span>
          </div>
          <div className="text-right flex-shrink-0">
            <span className="font-medium text-gray-900">{item.hours}h</span>
            <span className="text-gray-500 text-xs ml-1">({item.percentage}%)</span>
          </div>
        </div>
      ))}
    </div>
  );
}

export function TimeUtilizationPieChart({ period = "monthly" }: TimeUtilizationPieChartProps) {
  const [data, setData] = useState<TimeUtilizationBySource | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const fetchData = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      const result = await api.get<TimeUtilizationBySource>(
        `/performance/time-utilization-by-source?period=${period}`
      );
      setData(result);
    } catch (err) {
      console.error("Failed to fetch time utilization data:", err);
      setError("Failed to load data");
    } finally {
      setIsLoading(false);
    }
  }, [period]);

  useEffect(() => {
    fetchData();
  }, [fetchData]);

  // Loading state
  if (isLoading) {
    return (
      <Card className="h-full">
        <CardHeader className="pb-2">
          <h3 className="text-sm font-semibold text-navy-900">Time Utilization by Source</h3>
        </CardHeader>
        <CardContent>
          <div className="flex items-center justify-center py-8">
            <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-primary-600" />
          </div>
        </CardContent>
      </Card>
    );
  }

  // Error state
  if (error) {
    return (
      <Card className="h-full">
        <CardHeader className="pb-2">
          <h3 className="text-sm font-semibold text-navy-900">Time Utilization by Source</h3>
        </CardHeader>
        <CardContent>
          <div className="flex items-center justify-center py-6 text-red-600 text-sm">
            <svg className="w-4 h-4 mr-2" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" />
            </svg>
            {error}
          </div>
        </CardContent>
      </Card>
    );
  }

  // No data state
  if (!data || data.breakdown.length === 0) {
    return (
      <Card className="h-full">
        <CardHeader className="pb-2">
          <h3 className="text-sm font-semibold text-navy-900">Time Utilization by Source</h3>
        </CardHeader>
        <CardContent>
          <div className="flex flex-col items-center justify-center py-6 text-gray-500">
            <svg className="w-10 h-10 mb-2 text-gray-300" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M11 3.055A9.001 9.001 0 1020.945 13H11V3.055z" />
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M20.488 9H15V3.512A9.025 9.025 0 0120.488 9z" />
            </svg>
            <p className="text-sm">No entries for this period</p>
          </div>
        </CardContent>
      </Card>
    );
  }

  const periodLabel = period === "weekly" ? "This Week" : period === "monthly" ? "This Month" : "All Time";

  return (
    <Card className="h-full">
      <CardHeader className="pb-2">
        <div className="flex items-center justify-between">
          <div>
            <h3 className="text-sm font-semibold text-navy-900">Time Utilization by Source</h3>
            <p className="text-xs text-gray-500">{periodLabel}</p>
          </div>
          <div className="text-right">
            <div className="text-xl font-bold text-navy-900">{data.total_hours}h</div>
            <div className="text-xs text-gray-500">Total Logged</div>
          </div>
        </div>
      </CardHeader>
      <CardContent className="pt-2">
        <div className="flex items-start gap-4">
          {/* Pie Chart */}
          <div className="flex-shrink-0">
            <PieChart data={data.breakdown} size={140} />
          </div>
          
          {/* Legend */}
          <div className="flex-1 min-w-0">
            <Legend data={data.breakdown} />
          </div>
        </div>
        
        {/* Date range info */}
        <div className="mt-3 pt-3 border-t border-gray-100 text-xs text-gray-400 text-center">
          {new Date(data.start_date).toLocaleDateString("en-US", { month: "short", day: "numeric" })} - {new Date(data.end_date).toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" })}
        </div>
      </CardContent>
    </Card>
  );
}
