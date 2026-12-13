import { useState } from "react";

import { ChallengeView } from "@/components/ChallengeView";
import { ErrorAlert } from "@/components/ErrorAlert";
import { Header } from "@/components/Header";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { getHealth, type Challenge } from "@/lib/api";
import { useAsync } from "@/lib/use-async";

const TABS: { value: Challenge; label: string }[] = [
  { value: "mira", label: "Will Mira catch her bus?" },
  { value: "renewal", label: "Are the 12 buses booked?" },
];

function isChallenge(value: string): value is Challenge {
  return TABS.some((t) => t.value === value);
}

export default function ClassicView() {
  const health = useAsync("health", getHealth);
  const [tab, setTab] = useState<Challenge>("mira");

  return (
    <div className="min-h-screen">
      <Header health={health} />
      <div className="mx-auto flex max-w-[1600px] flex-col gap-4 px-6 py-4">
        {health.error && (
          <ErrorAlert
            title="The Chief server is not running"
            message={health.error}
            onRetry={() => window.location.reload()}
          />
        )}
        {!health.error && (
          <Tabs value={tab} onValueChange={(v) => isChallenge(v) && setTab(v)}>
            <TabsList>
              {TABS.map((t) => (
                <TabsTrigger key={t.value} value={t.value}>
                  {t.label}
                </TabsTrigger>
              ))}
            </TabsList>
            {TABS.map((t) => (
              <TabsContent
                key={t.value}
                value={t.value}
                forceMount
                className="mt-2 data-[state=inactive]:hidden"
              >
                <ChallengeView challenge={t.value} />
              </TabsContent>
            ))}
          </Tabs>
        )}
      </div>
    </div>
  );
}
