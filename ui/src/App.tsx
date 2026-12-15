import { Alert, AppShell, Badge, Container, Group, Loader, Select, Tabs, Text, Title } from "@mantine/core";
import { useEffect, useMemo, useState } from "react";

import { createApi, type CampaignSettings, type CampaignSummary } from "./api";
import { IndexPanel } from "./IndexPanel";
import { SettingsPanel } from "./SettingsPanel";

export function App({ token }: { token: string | null }) {
  const api = useMemo(() => (token ? createApi(token) : null), [token]);
  const [campaigns, setCampaigns] = useState<CampaignSummary[] | null>(null);
  const [slug, setSlug] = useState<string | null>(null);
  const [settings, setSettings] = useState<CampaignSettings | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!api) return;
    api
      .get<{ campaigns: CampaignSummary[]; last: string | null }>("/api/campaigns")
      .then((result) => {
        setCampaigns(result.campaigns);
        setSlug(result.last ?? result.campaigns[0]?.slug ?? null);
      })
      .catch((e: Error) => setError(e.message));
  }, [api]);

  useEffect(() => {
    if (!api || !slug) return;
    setSettings(null);
    api.get<CampaignSettings>(`/api/campaigns/${slug}`).then(setSettings, (e: Error) => setError(e.message));
  }, [api, slug]);

  if (!api) {
    return (
      <Container size="sm" py="xl">
        <Title order={2}>Matreus</Title>
        <Text mt="md">Open Matreus with the desktop app (matreus-app). This page needs the app's launch token.</Text>
      </Container>
    );
  }

  return (
    <AppShell header={{ height: 60 }} padding="md">
      <AppShell.Header>
        <Group h="100%" px="md" justify="space-between">
          <Title order={3}>Matreus</Title>
          <Group>
            {settings && !settings.ready && <Badge color="orange">Needs setup</Badge>}
            <Select
              aria-label="Campaign"
              w={280}
              data={(campaigns ?? []).map((c) => ({ value: c.slug, label: c.name }))}
              value={slug}
              onChange={setSlug}
              allowDeselect={false}
            />
          </Group>
        </Group>
      </AppShell.Header>
      <AppShell.Main>
        <Container size="lg">
          {error && (
            <Alert color="red" title="Something went wrong" withCloseButton onClose={() => setError(null)} mb="md">
              {error}
            </Alert>
          )}
          {!settings ? (
            <Loader mt="xl" />
          ) : (
            <Tabs defaultValue="settings" keepMounted={false}>
              <Tabs.List>
                <Tabs.Tab value="settings">Campaign settings</Tabs.Tab>
                <Tabs.Tab value="index" disabled={!settings.ready}>
                  Vault index
                </Tabs.Tab>
              </Tabs.List>
              <Tabs.Panel value="settings" pt="md">
                <SettingsPanel api={api} settings={settings} onSaved={setSettings} />
              </Tabs.Panel>
              <Tabs.Panel value="index" pt="md">
                <IndexPanel api={api} slug={settings.slug} />
              </Tabs.Panel>
            </Tabs>
          )}
        </Container>
      </AppShell.Main>
    </AppShell>
  );
}
