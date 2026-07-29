import { useRef, useState, type ReactNode } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { createFileRoute, Link } from "@tanstack/react-router";
import { Brain, FileText, LoaderCircle, Pencil, Settings, Trash2, UploadCloud, X } from "lucide-react";
import { TutorLayout } from "@/components/tutor/TutorLayout";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Textarea } from "@/components/ui/textarea";
import {
  createDigitalTwinExample,
  deleteDigitalTwinExample,
  deleteDigitalTwinResource,
  getProfile,
  listDigitalTwinExamples,
  listDigitalTwinResources,
  updateDigitalTwinExample,
  uploadDigitalTwinResource,
  type TeachingStyleExample,
  type TeachingStyleResource,
} from "@/lib/api";
import { translateUiText, useEduLang } from "@/lib/edumindUi";

export const Route = createFileRoute("/tutor/digital-twin")({
  head: () => ({ meta: [{ title: "Digital Twin - AI Tutor" }] }),
  component: TutorDigitalTwinPage,
});

function TutorDigitalTwinPage() {
  const [exampleText, setExampleText] = useState("");
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const queryClient = useQueryClient();
  const profileQuery = useQuery({ queryKey: ["auth", "profile"], queryFn: getProfile });
  const examplesQuery = useQuery({ queryKey: ["digital-twin", "examples"], queryFn: listDigitalTwinExamples });
  const resourcesQuery = useQuery({ queryKey: ["digital-twin", "resources"], queryFn: listDigitalTwinResources });
  const invalidateTwin = async () => Promise.all([
    queryClient.invalidateQueries({ queryKey: ["digital-twin", "examples"] }),
    queryClient.invalidateQueries({ queryKey: ["digital-twin", "resources"] }),
  ]);
  const createExampleMutation = useMutation({
    mutationFn: createDigitalTwinExample,
    onSuccess: async () => { setExampleText(""); await invalidateTwin(); },
  });
  const uploadMutation = useMutation({
    mutationFn: uploadDigitalTwinResource,
    onSuccess: async () => { setSelectedFile(null); if (fileInputRef.current) fileInputRef.current.value = ""; await invalidateTwin(); },
  });
  const updateExampleMutation = useMutation({ mutationFn: ({ id, text }: { id: number; text: string }) => updateDigitalTwinExample(id, { example_text: text }), onSuccess: invalidateTwin });
  const deleteExampleMutation = useMutation({ mutationFn: deleteDigitalTwinExample, onSuccess: invalidateTwin });
  const deleteResourceMutation = useMutation({ mutationFn: deleteDigitalTwinResource, onSuccess: invalidateTwin });

  return (
    <TutorLayout
      title="Digital Twin"
      subtitle="One teaching voice, shared across every subject, course, and grade you teach."
      actions={<Button asChild variant="outline"><Link to="/tutor/settings"><Settings className="h-4 w-4" /> Profile Settings</Link></Button>}
    >
      {(profileQuery.error || examplesQuery.error || resourcesQuery.error || createExampleMutation.error || uploadMutation.error || updateExampleMutation.error || deleteExampleMutation.error || deleteResourceMutation.error) && (
        <Alert variant="destructive"><AlertDescription>{profileQuery.error?.message ?? examplesQuery.error?.message ?? resourcesQuery.error?.message ?? createExampleMutation.error?.message ?? uploadMutation.error?.message ?? updateExampleMutation.error?.message ?? deleteExampleMutation.error?.message ?? deleteResourceMutation.error?.message}</AlertDescription></Alert>
      )}
      <div className="grid gap-5 xl:grid-cols-[340px_minmax(0,1fr)]">
        <div className="space-y-5">
          <Card className="shadow-soft">
            <CardHeader><CardTitle className="flex items-center gap-2 text-base"><Brain className="h-4 w-4 text-primary" /> Shared Twin Profile</CardTitle></CardHeader>
            <CardContent className="space-y-4">
              {profileQuery.isPending && <p className="text-sm text-muted-foreground">Loading profile...</p>}
              {profileQuery.data && <><ProfileBlock label="Teaching Style" value={profileQuery.data.teaching_style_summary} /><ProfileBlock label="AI Instructions" value={profileQuery.data.ai_instructions} /><Button asChild size="sm" variant="outline" className="w-full"><Link to="/tutor/settings">Edit Profile Guidance</Link></Button></>}
            </CardContent>
          </Card>
          <Card className="shadow-soft">
            <CardHeader><CardTitle className="text-base">How sharing works</CardTitle></CardHeader>
            <CardContent className="text-sm leading-6 text-muted-foreground">The profile, examples, and reference files on this page are used whenever your AI tutor responds, regardless of the learner's subject, course, or grade.</CardContent>
          </Card>
        </div>
        <div className="space-y-5">
          <Card className="shadow-soft">
            <CardHeader><CardTitle>Add Teaching Style Example</CardTitle></CardHeader>
            <CardContent>
              <form className="space-y-3" onSubmit={(event) => { event.preventDefault(); if (exampleText.trim()) createExampleMutation.mutate({ example_text: exampleText.trim() }); }}>
                <Textarea value={exampleText} onChange={(event) => setExampleText(event.target.value)} rows={6} placeholder="Write an explanation that captures how you teach. This will guide every course." />
                <Button type="submit" className="gradient-ai text-white" disabled={!exampleText.trim() || createExampleMutation.isPending}>{createExampleMutation.isPending && <LoaderCircle className="h-4 w-4 animate-spin" />} Save Shared Example</Button>
              </form>
            </CardContent>
          </Card>
          <Card className="shadow-soft">
            <CardHeader><CardTitle>Shared Reference File</CardTitle></CardHeader>
            <CardContent className="space-y-3">
              <p className="text-sm text-muted-foreground">Upload a PDF or TXT file that demonstrates your teaching voice. It will be available to every course. Maximum size: 50 MB.</p>
              <input
                ref={fileInputRef}
                type="file"
                accept="application/pdf,text/plain,.pdf,.txt"
                className="sr-only"
                onChange={(event) => setSelectedFile(event.target.files?.[0] ?? null)}
              />
              <Button
                type="button"
                variant="outline"
                disabled={uploadMutation.isPending}
                onClick={() => fileInputRef.current?.click()}
              >
                <UploadCloud className="h-4 w-4" />
                Choose PDF or TXT File
              </Button>
              {selectedFile && <div className="flex items-center justify-between gap-3 rounded-lg border bg-muted/30 px-3 py-2"><span className="truncate text-sm font-medium">{selectedFile.name}</span><Button type="button" size="sm" variant="outline" onClick={() => { setSelectedFile(null); if (fileInputRef.current) fileInputRef.current.value = ""; }}><X className="h-4 w-4" /> Clear</Button></div>}
              <Button type="button" className="gradient-ai text-white" disabled={!selectedFile || uploadMutation.isPending} onClick={() => selectedFile && uploadMutation.mutate(selectedFile)}>{uploadMutation.isPending ? <LoaderCircle className="h-4 w-4 animate-spin" /> : <UploadCloud className="h-4 w-4" />} Upload Shared Resource</Button>
            </CardContent>
          </Card>
          <Card className="shadow-soft">
            <CardHeader><CardTitle>Shared Style Examples</CardTitle></CardHeader>
            <CardContent className="space-y-3">
              {examplesQuery.isPending && <p className="text-sm text-muted-foreground">Loading examples...</p>}
              {examplesQuery.data?.length === 0 && <EmptyState icon={<Pencil className="h-7 w-7" />} text="No shared examples yet." />}
              {examplesQuery.data?.map((example) => <TeachingStyleExampleRow key={example.id} example={example} isSaving={updateExampleMutation.isPending} isDeleting={deleteExampleMutation.isPending} onSave={(text) => updateExampleMutation.mutate({ id: example.id, text })} onDelete={() => deleteExampleMutation.mutate(example.id)} />)}
            </CardContent>
          </Card>
          <Card className="shadow-soft">
            <CardHeader><CardTitle>Shared Style Files</CardTitle></CardHeader>
            <CardContent className="space-y-3">
              {resourcesQuery.isPending && <p className="text-sm text-muted-foreground">Loading files...</p>}
              {resourcesQuery.data?.length === 0 && <EmptyState icon={<FileText className="h-7 w-7" />} text="No shared reference files yet." />}
              {resourcesQuery.data?.map((resource) => <TeachingStyleResourceRow key={resource.id} resource={resource} isDeleting={deleteResourceMutation.isPending} onDelete={() => deleteResourceMutation.mutate(resource.id)} />)}
            </CardContent>
          </Card>
        </div>
      </div>
    </TutorLayout>
  );
}

function ProfileBlock({ label, value }: { label: string; value?: string | null }) { return <div className="rounded-lg border p-3"><div className="text-xs font-semibold text-muted-foreground">{label}</div><p className="mt-2 whitespace-pre-wrap text-sm leading-6">{value?.trim() || "Not configured yet."}</p></div>; }
function EmptyState({ icon, text }: { icon: ReactNode; text: string }) { return <div className="rounded-lg border border-dashed p-7 text-center text-sm text-muted-foreground"><div className="mx-auto w-fit">{icon}</div><p className="mt-2">{text}</p></div>; }
function TeachingStyleExampleRow({ example, isSaving, isDeleting, onSave, onDelete }: { example: TeachingStyleExample; isSaving: boolean; isDeleting: boolean; onSave: (text: string) => void; onDelete: () => void }) { const [editing, setEditing] = useState(false); const [draft, setDraft] = useState(example.example_text); const { lang } = useEduLang(); return <div className="rounded-lg border p-4"><div className="flex items-center justify-between gap-2"><Badge variant="secondary">Shared across all courses</Badge><div className="flex gap-2"><Button type="button" size="sm" variant="outline" onClick={() => setEditing((current) => !current)}><Pencil className="h-4 w-4" /> {editing ? "Cancel" : "Edit"}</Button><Button type="button" size="sm" variant="outline" className="text-destructive hover:text-destructive" disabled={isDeleting} onClick={() => { if (window.confirm(translateUiText("Delete this shared teaching style example?", lang))) onDelete(); }}><Trash2 className="h-4 w-4" /> Delete</Button></div></div>{editing ? <div className="mt-3 space-y-3"><Textarea value={draft} onChange={(event) => setDraft(event.target.value)} rows={5} /><Button type="button" size="sm" className="gradient-ai text-white" disabled={isSaving || !draft.trim() || draft.trim() === example.example_text} onClick={() => { onSave(draft.trim()); setEditing(false); }}>{isSaving && <LoaderCircle className="h-4 w-4 animate-spin" />} Save</Button></div> : <p className="mt-3 whitespace-pre-wrap text-sm leading-6">{example.example_text}</p>}</div>; }
function TeachingStyleResourceRow({ resource, isDeleting, onDelete }: { resource: TeachingStyleResource; isDeleting: boolean; onDelete: () => void }) { const { lang } = useEduLang(); return <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border p-4"><div className="min-w-0"><p className="truncate text-sm font-semibold">{resource.file_name}</p><p className="mt-1 text-xs text-muted-foreground">This file is used as a shared teaching-style reference.</p></div><div className="flex items-center gap-2"><Badge variant="secondary">{resource.processing_status}</Badge><Button type="button" size="sm" variant="outline" className="text-destructive hover:text-destructive" disabled={isDeleting} onClick={() => { if (window.confirm(translateUiText(`Delete "${resource.file_name}"?`, lang))) onDelete(); }}><Trash2 className="h-4 w-4" /> Delete</Button></div></div>; }
