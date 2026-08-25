"use client";

import { useState, useEffect, useCallback } from "react";
import { Card, CardHeader, CardContent, Button, Input } from "@/components/ui";
import { api } from "@/lib/api";
import type {
  KPIQuarter,
  KPIQuarterWithKPIs,
  KPIQuarterCreate,
  KPIDefinitionCreate,
} from "@/lib/types";

interface KPIManagementProps {
  onClose?: () => void;
}

export function KPIManagement({ onClose }: KPIManagementProps) {
  const [quarters, setQuarters] = useState<KPIQuarter[]>([]);
  const [selectedQuarter, setSelectedQuarter] = useState<KPIQuarterWithKPIs | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [isSaving, setIsSaving] = useState(false);

  // New quarter form
  const [showNewQuarterForm, setShowNewQuarterForm] = useState(false);
  const [newQuarter, setNewQuarter] = useState<KPIQuarterCreate>({
    name: "",
    year: new Date().getFullYear(),
    quarter: Math.ceil((new Date().getMonth() + 1) / 3),
    start_date: "",
    end_date: "",
    mandatory_count: 0,
  });

  // New KPI form
  const [showNewKpiForm, setShowNewKpiForm] = useState(false);
  const [newKpi, setNewKpi] = useState<KPIDefinitionCreate>({
    title: "",
    description: "",
    is_mandatory: false,
    order_index: 0,
  });

  const fetchQuarters = useCallback(async () => {
    setIsLoading(true);
    try {
      const result = await api.get<KPIQuarter[]>("/kpis/quarters?active_only=false");
      setQuarters(result);
      if (result.length > 0 && !selectedQuarter) {
        await loadQuarterDetails(result[0].id);
      }
    } catch (err) {
      console.error("Failed to fetch quarters:", err);
    } finally {
      setIsLoading(false);
    }
  }, []);

  const loadQuarterDetails = async (quarterId: string) => {
    try {
      const result = await api.get<KPIQuarterWithKPIs>(`/kpis/quarters/${quarterId}`);
      setSelectedQuarter(result);
    } catch (err) {
      console.error("Failed to load quarter details:", err);
    }
  };

  useEffect(() => {
    fetchQuarters();
  }, [fetchQuarters]);

  async function handleCreateQuarter() {
    if (!newQuarter.name || !newQuarter.start_date || !newQuarter.end_date) return;

    setIsSaving(true);
    try {
      await api.post("/kpis/quarters", newQuarter);
      setShowNewQuarterForm(false);
      setNewQuarter({
        name: "",
        year: new Date().getFullYear(),
        quarter: Math.ceil((new Date().getMonth() + 1) / 3),
        start_date: "",
        end_date: "",
        mandatory_count: 0,
      });
      await fetchQuarters();
    } catch (err) {
      console.error("Failed to create quarter:", err);
    } finally {
      setIsSaving(false);
    }
  }

  async function handleCreateKpi() {
    if (!selectedQuarter || !newKpi.title) return;

    setIsSaving(true);
    try {
      await api.post(`/kpis/quarters/${selectedQuarter.id}/kpis`, {
        ...newKpi,
        order_index: selectedQuarter.kpis.length,
      });
      setShowNewKpiForm(false);
      setNewKpi({
        title: "",
        description: "",
        is_mandatory: false,
        order_index: 0,
      });
      await loadQuarterDetails(selectedQuarter.id);
    } catch (err) {
      console.error("Failed to create KPI:", err);
    } finally {
      setIsSaving(false);
    }
  }

  async function handleDeleteKpi(kpiId: string) {
    if (!confirm("Are you sure you want to delete this KPI?")) return;

    try {
      await api.delete(`/kpis/${kpiId}`);
      if (selectedQuarter) {
        await loadQuarterDetails(selectedQuarter.id);
      }
    } catch (err) {
      console.error("Failed to delete KPI:", err);
    }
  }

  async function handleToggleMandatory(kpiId: string, currentValue: boolean) {
    try {
      await api.put(`/kpis/${kpiId}`, { is_mandatory: !currentValue });
      if (selectedQuarter) {
        await loadQuarterDetails(selectedQuarter.id);
      }
    } catch (err) {
      console.error("Failed to update KPI:", err);
    }
  }

  async function handleUpdateMandatoryCount(count: number) {
    if (!selectedQuarter) return;

    try {
      await api.put(`/kpis/quarters/${selectedQuarter.id}`, { mandatory_count: count });
      await loadQuarterDetails(selectedQuarter.id);
    } catch (err) {
      console.error("Failed to update mandatory count:", err);
    }
  }

  if (isLoading) {
    return (
      <Card>
        <CardContent className="py-12">
          <div className="text-center text-gray-500 animate-pulse">
            Loading KPI management...
          </div>
        </CardContent>
      </Card>
    );
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-xl font-bold text-navy-900">KPI Management</h2>
          <p className="text-sm text-gray-500">Manage quarterly KPIs for your team</p>
        </div>
        <div className="flex items-center gap-2">
          <Button
            variant="secondary"
            onClick={() => setShowNewQuarterForm(true)}
          >
            + New Quarter
          </Button>
          {onClose && (
            <Button variant="ghost" onClick={onClose}>
              ✕
            </Button>
          )}
        </div>
      </div>

      {/* New Quarter Form */}
      {showNewQuarterForm && (
        <Card className="border-primary-200 bg-primary-50/50">
          <CardHeader>
            <h3 className="font-semibold text-navy-900">Create New Quarter</h3>
          </CardHeader>
          <CardContent>
            <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
              <Input
                label="Quarter Name"
                placeholder="Q3 2026"
                value={newQuarter.name}
                onChange={(e) => setNewQuarter({ ...newQuarter, name: e.target.value })}
              />
              <Input
                label="Year"
                type="number"
                value={newQuarter.year}
                onChange={(e) => setNewQuarter({ ...newQuarter, year: parseInt(e.target.value) })}
              />
              <Input
                label="Start Date"
                type="date"
                value={newQuarter.start_date}
                onChange={(e) => setNewQuarter({ ...newQuarter, start_date: e.target.value })}
              />
              <Input
                label="End Date"
                type="date"
                value={newQuarter.end_date}
                onChange={(e) => setNewQuarter({ ...newQuarter, end_date: e.target.value })}
              />
            </div>
            <div className="flex items-center gap-4 mt-4">
              <div className="w-48">
                <Input
                  label="Mandatory KPIs Count"
                  type="number"
                  min="0"
                  value={newQuarter.mandatory_count}
                  onChange={(e) => setNewQuarter({ ...newQuarter, mandatory_count: parseInt(e.target.value) || 0 })}
                />
              </div>
              <div className="flex items-center gap-2 mt-6">
                <Button onClick={handleCreateQuarter} disabled={isSaving}>
                  {isSaving ? "Creating..." : "Create Quarter"}
                </Button>
                <Button variant="ghost" onClick={() => setShowNewQuarterForm(false)}>
                  Cancel
                </Button>
              </div>
            </div>
          </CardContent>
        </Card>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-4 gap-6">
        {/* Quarter List */}
        <div className="lg:col-span-1">
          <Card>
            <CardHeader>
              <h3 className="font-semibold text-navy-900">Quarters</h3>
            </CardHeader>
            <CardContent className="p-0">
              <div className="divide-y divide-gray-100">
                {quarters.length === 0 ? (
                  <div className="px-4 py-8 text-center text-gray-500 text-sm">
                    No quarters yet. Create one to get started.
                  </div>
                ) : (
                  quarters.map((quarter) => (
                    <button
                      key={quarter.id}
                      onClick={() => loadQuarterDetails(quarter.id)}
                      className={`w-full px-4 py-3 text-left hover:bg-gray-50 transition-colors ${
                        selectedQuarter?.id === quarter.id ? "bg-primary-50 border-l-4 border-primary-600" : ""
                      }`}
                    >
                      <p className="font-medium text-navy-900">{quarter.name}</p>
                      <p className="text-xs text-gray-500">
                        {quarter.kpi_count || 0} KPIs • {quarter.mandatory_kpi_count || 0} required
                      </p>
                      {!quarter.is_active && (
                        <span className="inline-block mt-1 px-1.5 py-0.5 bg-gray-100 text-gray-600 text-xs rounded">
                          Inactive
                        </span>
                      )}
                    </button>
                  ))
                )}
              </div>
            </CardContent>
          </Card>
        </div>

        {/* KPI Details */}
        <div className="lg:col-span-3">
          {selectedQuarter ? (
            <Card>
              <CardHeader className="border-b border-gray-200">
                <div className="flex items-center justify-between">
                  <div>
                    <h3 className="text-lg font-semibold text-navy-900">{selectedQuarter.name} KPIs</h3>
                    <p className="text-sm text-gray-500">
                      {new Date(selectedQuarter.start_date).toLocaleDateString()} - {new Date(selectedQuarter.end_date).toLocaleDateString()}
                    </p>
                  </div>
                  <div className="flex items-center gap-4">
                    <div className="flex items-center gap-2">
                      <label className="text-sm text-gray-600">Mandatory count:</label>
                      <input
                        type="number"
                        min="0"
                        max={selectedQuarter.kpis.length}
                        value={selectedQuarter.mandatory_count}
                        onChange={(e) => handleUpdateMandatoryCount(parseInt(e.target.value) || 0)}
                        className="w-16 px-2 py-1 text-sm border border-gray-300 rounded"
                      />
                    </div>
                    <Button size="sm" onClick={() => setShowNewKpiForm(true)}>
                      + Add KPI
                    </Button>
                  </div>
                </div>
              </CardHeader>
              <CardContent className="p-0">
                {/* New KPI Form */}
                {showNewKpiForm && (
                  <div className="p-4 bg-blue-50 border-b border-blue-100">
                    <h4 className="font-medium text-navy-900 mb-3">Add New KPI</h4>
                    <div className="space-y-3">
                      <Input
                        label="KPI Title"
                        placeholder="e.g., Complete AWS Certification"
                        value={newKpi.title}
                        onChange={(e) => setNewKpi({ ...newKpi, title: e.target.value })}
                      />
                      <div>
                        <label className="block text-sm font-medium text-gray-700 mb-1">
                          Description
                        </label>
                        <textarea
                          placeholder="Describe what needs to be accomplished..."
                          value={newKpi.description || ""}
                          onChange={(e) => setNewKpi({ ...newKpi, description: e.target.value })}
                          className="w-full px-3 py-2 text-sm border border-gray-300 rounded-md focus:ring-2 focus:ring-primary-500"
                          rows={2}
                        />
                      </div>
                      <div className="flex items-center gap-2">
                        <input
                          type="checkbox"
                          id="is_mandatory"
                          checked={newKpi.is_mandatory}
                          onChange={(e) => setNewKpi({ ...newKpi, is_mandatory: e.target.checked })}
                          className="rounded border-gray-300"
                        />
                        <label htmlFor="is_mandatory" className="text-sm text-gray-700">
                          Mark as mandatory
                        </label>
                      </div>
                      <div className="flex items-center gap-2">
                        <Button onClick={handleCreateKpi} disabled={isSaving || !newKpi.title}>
                          {isSaving ? "Adding..." : "Add KPI"}
                        </Button>
                        <Button variant="ghost" onClick={() => setShowNewKpiForm(false)}>
                          Cancel
                        </Button>
                      </div>
                    </div>
                  </div>
                )}

                {/* KPI List */}
                <div className="divide-y divide-gray-100">
                  {selectedQuarter.kpis.length === 0 ? (
                    <div className="px-4 py-12 text-center text-gray-500">
                      <div className="w-12 h-12 mx-auto mb-2 rounded-full bg-gray-100 flex items-center justify-center">
                        <svg className="w-6 h-6 text-gray-400" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2" />
                        </svg>
                      </div>
                      <p>No KPIs defined yet.</p>
                      <p className="text-sm">Click &quot;Add KPI&quot; to create the first one.</p>
                    </div>
                  ) : (
                    selectedQuarter.kpis.map((kpi, index) => (
                      <div key={kpi.id} className="px-4 py-3 hover:bg-gray-50">
                        <div className="flex items-start gap-3">
                          <span className="text-gray-400 text-sm font-medium mt-0.5">
                            {index + 1}.
                          </span>
                          <div className="flex-1">
                            <div className="flex items-center gap-2">
                              <span className="font-medium text-navy-900">{kpi.title}</span>
                              {kpi.is_mandatory && (
                                <span className="px-1.5 py-0.5 bg-red-100 text-red-700 text-xs font-medium rounded">
                                  Required
                                </span>
                              )}
                            </div>
                            {kpi.description && (
                              <p className="text-sm text-gray-500 mt-1">{kpi.description}</p>
                            )}
                          </div>
                          <div className="flex items-center gap-2">
                            <button
                              onClick={() => handleToggleMandatory(kpi.id, kpi.is_mandatory)}
                              className={`px-2 py-1 text-xs rounded ${
                                kpi.is_mandatory
                                  ? "bg-red-100 text-red-700 hover:bg-red-200"
                                  : "bg-gray-100 text-gray-600 hover:bg-gray-200"
                              }`}
                            >
                              {kpi.is_mandatory ? "Required" : "Optional"}
                            </button>
                            <button
                              onClick={() => handleDeleteKpi(kpi.id)}
                              className="p-1 text-gray-400 hover:text-red-600 hover:bg-red-50 rounded"
                              title="Delete KPI"
                            >
                              🗑️
                            </button>
                          </div>
                        </div>
                      </div>
                    ))
                  )}
                </div>
              </CardContent>
            </Card>
          ) : (
            <Card>
              <CardContent className="py-12 text-center text-gray-500">
                Select a quarter to view and manage its KPIs
              </CardContent>
            </Card>
          )}
        </div>
      </div>
    </div>
  );
}
