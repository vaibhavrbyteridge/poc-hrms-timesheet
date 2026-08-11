"use client";

import { Card, CardHeader, CardContent } from "@/components/ui";

export default function AdminPage() {
  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold text-gray-900">Administration</h1>

      {/* Responsive grid: single-column below 768px, multi-column at/above 768px */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4 sm:gap-6">
        {/* User Management */}
        <Card>
          <CardHeader>
            <h2 className="text-lg font-semibold text-gray-900">
              User Management
            </h2>
          </CardHeader>
          <CardContent>
            <p className="text-gray-700 text-sm">
              Manage user accounts and roles.
            </p>
          </CardContent>
        </Card>

        {/* Audit Logs */}
        <Card>
          <CardHeader>
            <h2 className="text-lg font-semibold text-gray-900">
              Audit Logs
            </h2>
          </CardHeader>
          <CardContent>
            <p className="text-gray-700 text-sm">
              View timesheet modification history and compliance logs.
            </p>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
