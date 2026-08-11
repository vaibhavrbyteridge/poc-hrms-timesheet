"use client";

import { Card } from "@/components/ui";
import { ChatInterface } from "@/components/chat";

export default function ChatPage() {
  return (
    <div className="h-[calc(100vh-10rem)] flex flex-col">
      <h1 className="text-2xl font-bold text-gray-900 mb-4">AI Chat</h1>

      <Card className="flex-1 flex flex-col overflow-hidden">
        <ChatInterface />
      </Card>
    </div>
  );
}
