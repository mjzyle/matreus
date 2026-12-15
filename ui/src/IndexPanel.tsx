import { Alert, Button, Card, Group, List, Paper, SimpleGrid, Stack, Text, Title } from "@mantine/core";
import { useEffect, useState } from "react";

import type { Api, Attention, IndexStats } from "./api";

export function IndexPanel({ api, slug }: { api: Api; slug: string }) {
  const [stats, setStats] = useState<IndexStats | null>(null);
  const [attention, setAttention] = useState<Attention | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function load() {
    setStats(await api.get<IndexStats>(`/api/campaigns/${slug}/index`));
    setAttention(await api.get<Attention>(`/api/campaigns/${slug}/index/attention`));
  }

  async function refresh() {
    setBusy(true);
    setError(null);
    try {
      await api.post(`/api/campaigns/${slug}/index/refresh`);
      await load();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  useEffect(() => {
    refresh();
  }, [slug]);

  return (
    <Stack>
      <Group justify="space-between">
        <Text size="sm" c="dimmed">
          The index is a cache of the vault's structure, kept outside the vault. It updates when notes change,
          and can be rebuilt any time.
        </Text>
        <Button variant="default" onClick={refresh} loading={busy}>
          Refresh
        </Button>
      </Group>
      {error && <Alert color="red">{error}</Alert>}
      {stats && (
        <SimpleGrid cols={4}>
          <Stat label="Notes" value={stats.notes} />
          <Stat label="Not ready (#wip)" value={stats.wip} />
          <Stat label="Still #placeholder" value={stats.with_placeholder} />
          <Stat label="No Vault-only line" value={stats.without_vault_only} />
        </SimpleGrid>
      )}
      {attention && (
        <SimpleGrid cols={3}>
          <NoteList title="Not ready for players (#wip)" notes={attention.wip} />
          <NoteList title="Draft text (#placeholder)" notes={attention.placeholder} />
          <NoteList title="No Vault-only line or cut" notes={attention.no_vault_only} />
        </SimpleGrid>
      )}
    </Stack>
  );
}

function Stat({ label, value }: { label: string; value: number }) {
  return (
    <Paper radius="sm" p="md" className="es-stat">
      <Text fz={34} fw={700} lh={1.1} className="es-stat-value">{value}</Text>
      <Text size="sm" c="dimmed">{label}</Text>
    </Paper>
  );
}

function NoteList({ title, notes }: { title: string; notes: string[] }) {
  return (
    <Card withBorder>
      <Title order={5} mb="xs">{title}</Title>
      {notes.length === 0 ? (
        <Text size="sm" c="dimmed">None</Text>
      ) : (
        <List size="sm" spacing={2}>
          {notes.map((note) => (
            <List.Item key={note} className="mono">{note}</List.Item>
          ))}
        </List>
      )}
    </Card>
  );
}
