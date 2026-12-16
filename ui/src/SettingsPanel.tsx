import { Alert, Badge, Button, Card, Group, Select, Stack, Table, Text, TextInput, Title } from "@mantine/core";
import { useEffect, useState } from "react";

import { ApiError, type Api, type CampaignSettings, type RulebookCatalog, type RulebookChoice } from "./api";
import { pickFolder } from "./native";

interface Props {
  api: Api;
  settings: CampaignSettings;
  onSaved: (settings: CampaignSettings) => void;
}

const SOURCE_LABELS = { app: "set in the app", env: "from .env", default: "bundled sample", unset: "not set" };

export function SettingsPanel({ api, settings, onSaved }: Props) {
  return (
    <Stack>
      {settings.problems.length > 0 && (
        <Alert color="orange" title="Finish setting up this campaign">
          {settings.problems.map((p) => (
            <Text key={p} size="sm">{p}</Text>
          ))}
        </Alert>
      )}
      <LocationsCard api={api} settings={settings} onSaved={onSaved} />
      <RulebooksCard api={api} settings={settings} onSaved={onSaved} />
      <DetailsCard settings={settings} />
    </Stack>
  );
}

function LocationsCard({ api, settings, onSaved }: Props) {
  const [values, setValues] = useState<Record<string, string>>({});
  const [status, setStatus] = useState<{ ok: boolean; text: string } | null>(null);
  useEffect(() => {
    setValues(Object.fromEntries(settings.locations.map((l) => [l.env, l.value ?? ""])));
  }, [settings]);
  // Clear the "Saved" message only when switching campaigns, not when a save updates the settings.
  useEffect(() => setStatus(null), [settings.slug]);

  const changed = settings.locations.filter((l) => (values[l.env] ?? "") !== (l.value ?? ""));

  async function browse(env: string) {
    try {
      const path = await pickFolder(api, values[env]);
      if (path) setValues((v) => ({ ...v, [env]: path }));
    } catch (e) {
      setStatus({ ok: false, text: (e as Error).message });
    }
  }

  async function save() {
    try {
      const body = { values: Object.fromEntries(changed.map((l) => [l.env, values[l.env] || null])) };
      onSaved(await api.put<CampaignSettings>(`/api/campaigns/${settings.slug}/locations`, body));
      setStatus({ ok: true, text: "Saved on this computer." });
    } catch (e) {
      setStatus({ ok: false, text: e instanceof ApiError ? e.message : String(e) });
    }
  }

  return (
    <Card withBorder>
      <Title order={4}>Locations on this computer</Title>
      <Text c="dimmed" mb="sm" className="es-flavor">
        Saved in the app's local settings, never in campaign.yaml or the repo.
      </Text>
      <Stack gap="xs">
        {settings.locations.map((location) => (
          <Group key={location.env} align="end" wrap="nowrap">
            <TextInput
              style={{ flex: 1 }}
              label={location.label}
              description={`${location.env} · ${SOURCE_LABELS[location.source]}`}
              value={values[location.env] ?? ""}
              onChange={(event) => {
                // Read the value now: React clears currentTarget once the handler returns.
                const value = event.currentTarget.value;
                setValues((v) => ({ ...v, [location.env]: value }));
              }}
              error={location.kind === "folder" && location.value && location.exists === false ? "Folder not found" : undefined}
            />
            {location.kind === "folder" && (
              <Button variant="default" onClick={() => browse(location.env)}>
                Browse…
              </Button>
            )}
          </Group>
        ))}
      </Stack>
      <Group mt="md">
        <Button onClick={save} disabled={changed.length === 0}>
          Save locations
        </Button>
        {status && <Text size="sm" c={status.ok ? "moon" : "red"}>{status.text}</Text>}
      </Group>
    </Card>
  );
}

function RulebooksCard({ api, settings, onSaved }: Props) {
  const [catalog, setCatalog] = useState<RulebookCatalog | null>(null);
  const [choices, setChoices] = useState<Record<string, RulebookChoice>>(settings.rulebooks);
  const [status, setStatus] = useState<{ ok: boolean; text: string } | null>(null);
  useEffect(() => {
    api.get<RulebookCatalog>("/api/rulebooks/catalog").then(setCatalog, () => setCatalog(null));
  }, [api]);
  useEffect(() => setChoices(settings.rulebooks), [settings]);
  useEffect(() => setStatus(null), [settings.slug]);

  if (!catalog) return null;
  const editions = (book: string) => catalog.books.find((b) => b.book === book)?.editions ?? [];
  const update = (kind: string, change: Partial<RulebookChoice>) =>
    setChoices((c) => ({ ...c, [kind]: { ...c[kind], ...change } }));

  async function save() {
    try {
      const body = {
        choices: Object.fromEntries(
          Object.entries(choices).map(([kind, c]) => [kind, { book: c.book, edition: c.edition, pages: c.pages || null }]),
        ),
      };
      onSaved(await api.put<CampaignSettings>(`/api/campaigns/${settings.slug}/rulebooks`, body));
      setStatus({ ok: true, text: "Saved to campaign.yaml." });
    } catch (e) {
      setStatus({ ok: false, text: (e as Error).message });
    }
  }

  return (
    <Card withBorder>
      <Title order={4}>Rulebooks</Title>
      <Text c="dimmed" mb="sm" className="es-flavor">
        Which book and edition each kind of rule comes from. Cards and agents cite these.
      </Text>
      <Table>
        <Table.Thead>
          <Table.Tr>
            <Table.Th>Rules for</Table.Th>
            <Table.Th>Book</Table.Th>
            <Table.Th>Edition</Table.Th>
            <Table.Th>Page lookup</Table.Th>
          </Table.Tr>
        </Table.Thead>
        <Table.Tbody>
          {catalog.kinds.map(({ kind, label }) => {
            const choice = choices[kind];
            if (!choice) return null;
            return (
              <Table.Tr key={kind}>
                <Table.Td>{label}</Table.Td>
                <Table.Td>
                  <Select
                    aria-label={`${label} book`}
                    data={catalog.books.map((b) => ({ value: b.book, label: b.title }))}
                    value={choice.book}
                    onChange={(book) => book && update(kind, { book, edition: editions(book).at(-1) ?? "" })}
                    allowDeselect={false}
                  />
                </Table.Td>
                <Table.Td>
                  <Select
                    aria-label={`${label} edition`}
                    data={editions(choice.book)}
                    value={choice.edition}
                    onChange={(edition) => edition && update(kind, { edition })}
                    allowDeselect={false}
                  />
                </Table.Td>
                <Table.Td>
                  <Select
                    aria-label={`${label} page lookup`}
                    placeholder="None"
                    data={settings.page_files}
                    value={choice.pages}
                    onChange={(pages) => update(kind, { pages })}
                    clearable
                  />
                </Table.Td>
              </Table.Tr>
            );
          })}
        </Table.Tbody>
      </Table>
      <Group mt="md">
        <Button onClick={save}>Save rulebooks</Button>
        {status && <Text size="sm" c={status.ok ? "moon" : "red"}>{status.text}</Text>}
      </Group>
    </Card>
  );
}

function DetailsCard({ settings }: { settings: CampaignSettings }) {
  const rows: [string, React.ReactNode][] = [
    ["Story folder", settings.story_dir],
    ["Site chapters", settings.site.chapters_dir],
    ["Site images", settings.site.images_dir],
    ["Home page", settings.home ? `${settings.home.note} → ${settings.home.site_file}` : "—"],
    ["Linked pages", settings.linked_pages ? `${settings.linked_pages.url} (never from: ${(settings.linked_pages.exclude_dirs ?? []).join(", ")})` : "—"],
    ["Handouts", settings.handouts?.dir ?? "—"],
    ["Mechanics (vault only)", settings.mechanics?.items_dir ?? "—"],
  ];
  return (
    <Card withBorder>
      <Title order={4}>Campaign structure</Title>
      <Text c="dimmed" mb="sm" className="es-flavor">
        From campaign.yaml. Read-only here for now.
      </Text>
      <Table>
        <Table.Tbody>
          {rows.map(([label, value]) => (
            <Table.Tr key={label}>
              <Table.Td w={220}>{label}</Table.Td>
              <Table.Td className="mono">{value ?? "—"}</Table.Td>
            </Table.Tr>
          ))}
          {settings.wiki.map((category) => (
            <Table.Tr key={category.name}>
              <Table.Td>Wiki: {category.name}</Table.Td>
              <Table.Td>
                <Text size="sm">Publishes only these details and sections:</Text>
                <Group gap={4} mt={4}>
                  {[...(category.publish_details ?? []), ...(category.publish_sections ?? [])].map((name) => (
                    <Badge key={name} variant="light">{name}</Badge>
                  ))}
                </Group>
              </Table.Td>
            </Table.Tr>
          ))}
        </Table.Tbody>
      </Table>
    </Card>
  );
}
