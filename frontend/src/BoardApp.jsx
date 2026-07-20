import { useState, useEffect } from 'react';
import Stage1 from './components/Stage1';
import Stage2 from './components/Stage2';
import Stage3 from './components/Stage3';
import ReactMarkdown from 'react-markdown';
import Modal from './components/Modal';
import PromptForm from './components/PromptForm';
import SimpleForm from './components/SimpleForm';
import Accordion from './components/Accordion';
import MandatePage from './pages/MandatePage';
import MembersPage from './pages/MembersPage';
import { api } from './api';
import './App.css';
import './BoardApp.css';

/**
 * The AI Board console.
 *
 * Left rail: the agenda tree (agendas -> topics -> prompts). Each agenda line is
 * one prompt. Right panel: the selected prompt's deliberation (the reused
 * Stage1/2/3 views) OR a "Run the board" action if it hasn't deliberated yet.
 *
 * This is the human door. It calls the SAME run_board the injection CLI calls
 * (api.runPrompt -> POST .../run). One engine, two doors.
 */
export default function BoardApp() {
  const [agendas, setAgendas] = useState([]);
  const [currentAgenda, setCurrentAgenda] = useState(null); // full tree
  const [selectedPrompt, setSelectedPrompt] = useState(null); // { topicId, prompt }
  const [running, setRunning] = useState(false);
  const [summarizing, setSummarizing] = useState(false);
  const [agendaSummarizing, setAgendaSummarizing] = useState(false);
  const [personas, setPersonas] = useState(null);
  const [view, setView] = useState('console'); // 'console' | 'mandate' | 'members'

  // modal state (replaces window.prompt/confirm) — one active modal at a time
  const [modal, setModal] = useState(null); // 'new-agenda' | 'add-topic' | {type:'add-prompt', topicId} | 'address' | 'staged'
  const [stagedPath, setStagedPath] = useState('');

  useEffect(() => {
    loadAgendas();
    api.getBoardPersonas().then(setPersonas).catch(() => {});
  }, []);

  const loadAgendas = async () => {
    try {
      setAgendas(await api.listAgendas());
    } catch (e) {
      console.error('load agendas failed', e);
    }
  };

  const openAgenda = async (id) => {
    try {
      const a = await api.getAgenda(id);
      setCurrentAgenda(a);
      setSelectedPrompt(null);
    } catch (e) {
      console.error('open agenda failed', e);
    }
  };

  const refreshCurrent = async () => {
    if (currentAgenda) {
      const a = await api.getAgenda(currentAgenda.id);
      setCurrentAgenda(a);
      // keep selection fresh
      if (selectedPrompt) {
        for (const t of a.topics) {
          const p = t.prompts.find((x) => x.id === selectedPrompt.prompt.id);
          if (p) setSelectedPrompt({ topicId: t.id, prompt: p });
        }
      }
    }
  };

  // --- modal submit callbacks (the forms call these) ---

  const submitNewAgenda = async ({ value, kind }) => {
    const a = await api.createAgenda(value, kind);
    await loadAgendas();
    openAgenda(a.id);
  };

  const submitAddTopic = async (title) => {
    if (!currentAgenda) return;
    await api.addTopic(currentAgenda.id, title);
    refreshCurrent();
  };

  const submitAddPrompt = async ({ text, justification }) => {
    const topicId = modal?.topicId;
    if (!currentAgenda || !topicId) return;
    await api.addPrompt(currentAgenda.id, topicId, text, justification);
    refreshCurrent();
  };

  const submitAddress = async (action) => {
    if (!selectedPrompt || !currentAgenda) return;
    await api.setAction(currentAgenda.id, selectedPrompt.prompt.id, action);
    refreshCurrent();
  };

  const handleRun = async () => {
    if (!selectedPrompt || !currentAgenda) return;
    setRunning(true);
    try {
      await api.runPrompt(currentAgenda.id, selectedPrompt.prompt.id);
      await refreshCurrent();
    } catch (e) {
      alert('The board run failed: ' + e.message);
    } finally {
      setRunning(false);
    }
  };

  const handleStageToAtlas = async () => {
    if (!selectedPrompt || !currentAgenda) return;
    try {
      const r = await api.stageToAtlas(currentAgenda.id, selectedPrompt.prompt.id);
      setStagedPath(r.path);
      setModal('staged');
    } catch (e) {
      alert('Staging failed: ' + e.message);
    }
  };

  const handleSummarizePrompt = async () => {
    if (!selectedPrompt || !currentAgenda) return;
    setSummarizing(true);
    try {
      await api.summarizePrompt(currentAgenda.id, selectedPrompt.prompt.id);
      await refreshCurrent();
    } catch (e) {
      alert('Summary failed: ' + e.message);
    } finally {
      setSummarizing(false);
    }
  };

  const handleSummarizeAgenda = async () => {
    if (!currentAgenda) return;
    setAgendaSummarizing(true);
    try {
      await api.summarizeAgenda(currentAgenda.id);
      await refreshCurrent();
    } catch (e) {
      alert('Agenda summary failed: ' + e.message);
    } finally {
      setAgendaSummarizing(false);
    }
  };

  // Copy the full ruling as JSON to the clipboard.
  const handleCopyJson = async () => {
    if (!selectedPrompt) return;
    const data = {
      agenda: currentAgenda?.title,
      topic: selectedPrompt.topicId,
      question: selectedPrompt.prompt.text,
      justification: selectedPrompt.prompt.justification,
      summary: selectedPrompt.prompt.summary || null,
      action_taken: selectedPrompt.prompt.action_taken || null,
      record: selectedPrompt.prompt.record,
    };
    try {
      await navigator.clipboard.writeText(JSON.stringify(data, null, 2));
      alert('Ruling copied to clipboard as JSON.');
    } catch (e) {
      alert('Copy failed: ' + e.message);
    }
  };

  const rec = selectedPrompt?.prompt?.record;

  return (
    <div className="board-app">
      {/* Left rail — nav + (in console view) the agenda tree */}
      <aside className="board-rail">
        <div className="board-rail-head">
          <div className="board-brand">The Advisory Board</div>
        </div>

        {/* the menu */}
        <nav className="board-nav">
          <button className={`nav-item ${view === 'console' ? 'active' : ''}`} onClick={() => setView('console')}>
            Console
          </button>
          <button className={`nav-item ${view === 'mandate' ? 'active' : ''}`} onClick={() => setView('mandate')}>
            Mandate
          </button>
          <button className={`nav-item ${view === 'members' ? 'active' : ''}`} onClick={() => setView('members')}>
            The Board
          </button>
        </nav>

        {/* agenda tree only in console view */}
        {view === 'console' && (
          <>
            <button className="board-new" onClick={() => setModal('new-agenda')}>+ New agenda</button>
            <div className="agenda-list">
              {agendas.map((a) => (
                <button
                  key={a.id}
                  className={`agenda-item ${currentAgenda?.id === a.id ? 'active' : ''}`}
                  onClick={() => openAgenda(a.id)}
                >
                  <div className="agenda-title">{a.title}</div>
                  <div className="agenda-meta">
                    {a.kind} · {a.prompt_count} prompts · {a.deliberated_count} run
                  </div>
                </button>
              ))}
              {agendas.length === 0 && <div className="empty-hint">No agendas yet.</div>}
            </div>
          </>
        )}
      </aside>

      {/* Right panel */}
      <main className="board-main">
        {view === 'mandate' && <MandatePage />}
        {view === 'members' && <MembersPage personas={personas} />}

        {view === 'console' && !currentAgenda && (
          <div className="board-empty">
            <h2>The Advisory Board</h2>
            <p>Six external advisors + an inocta-context chair. Open an agenda or create one, add a topic, then a prompt, then run the board. New to the board? See the <button className="inline-link" onClick={() => setView('mandate')}>Mandate</button> or meet <button className="inline-link" onClick={() => setView('members')}>the members</button>.</p>
          </div>
        )}

        {view === 'console' && currentAgenda && (
          <div className="board-tree-panel">
            <div className="agenda-head">
              <h2>{currentAgenda.title}</h2>
              <div className="agenda-head-actions">
                <button className="agenda-summary-btn" onClick={handleSummarizeAgenda} disabled={agendaSummarizing}>
                  {agendaSummarizing ? 'Summarizing…' : (currentAgenda.summary ? 'Refresh summary' : 'Summarize agenda')}
                </button>
                <button onClick={() => setModal('add-topic')}>+ Topic</button>
              </div>
            </div>

            {/* Agenda-wide executive summary (reads all rulings) */}
            {currentAgenda.summary && (
              <div className="agenda-summary markdown-content">
                <div className="agenda-summary-label">Agenda executive summary</div>
                <ReactMarkdown>{currentAgenda.summary}</ReactMarkdown>
              </div>
            )}

            <div className="board-columns">
              {/* the tree */}
              <div className="tree-col">
                {currentAgenda.topics.map((t) => (
                  <div key={t.id} className="topic-block">
                    <div className="topic-title">{t.title}</div>
                    {t.prompts.map((p) => (
                      <button
                        key={p.id}
                        className={`prompt-line ${selectedPrompt?.prompt?.id === p.id ? 'active' : ''} status-${p.status}`}
                        onClick={() => setSelectedPrompt({ topicId: t.id, prompt: p })}
                      >
                        <span className="prompt-dot" />
                        <span className="prompt-text">{p.text}</span>
                        <span className="prompt-status">{p.status}</span>
                      </button>
                    ))}
                    <button className="add-prompt" onClick={() => setModal({ type: 'add-prompt', topicId: t.id })}>+ prompt</button>
                  </div>
                ))}
                {currentAgenda.topics.length === 0 && (
                  <div className="empty-hint">Add a topic to start.</div>
                )}
              </div>

              {/* the deliberation */}
              <div className="delib-col">
                {!selectedPrompt && <div className="empty-hint">Select a prompt to see its deliberation.</div>}

                {selectedPrompt && (
                  <div className="delib">
                    <div className="delib-prompt">{selectedPrompt.prompt.text}</div>

                    {!rec && (
                      <div className="run-cta">
                        <p>This prompt has not been deliberated yet.</p>
                        <button className="run-board-btn" onClick={handleRun} disabled={running}>
                          {running ? 'The board is convening…' : 'Run the board'}
                        </button>
                        {running && <p className="run-note">Six members answer, then cross-review, then the chair synthesizes. This takes a few minutes.</p>}
                      </div>
                    )}

                    {rec && (
                      <div className="ruling">
                        {/* toolbar: copy JSON + stage */}
                        <div className="ruling-toolbar">
                          <button className="tool-chip" onClick={handleCopyJson}>Copy JSON</button>
                          <button className="tool-chip" onClick={handleStageToAtlas}>Stage to Atlas</button>
                        </div>

                        {/* Executive summary card (new — the scannable top) */}
                        <div className="exec-summary-card">
                          <div className="exec-summary-head">
                            <span className="exec-summary-label">Executive summary</span>
                            {!selectedPrompt.prompt.summary && (
                              <button className="exec-gen-btn" onClick={handleSummarizePrompt} disabled={summarizing}>
                                {summarizing ? 'Generating…' : 'Generate'}
                              </button>
                            )}
                          </div>
                          {selectedPrompt.prompt.summary ? (
                            <div className="exec-summary-body markdown-content">
                              <ReactMarkdown>{selectedPrompt.prompt.summary}</ReactMarkdown>
                            </div>
                          ) : (
                            <p className="exec-summary-empty">
                              No summary yet. Generate a quick executive summary (a cheap prompt) before opening the full ruling.
                            </p>
                          )}
                        </div>

                        {/* Accordions — all closed by default, open what you want */}
                        <Accordion title="The Chair's ruling" subtitle={rec.stage3?.model}>
                          <Stage3 finalResponse={rec.stage3} />
                        </Accordion>
                        <Accordion title="The voting" subtitle={`${rec.metadata?.aggregate_rankings?.length || 0} members ranked`}>
                          <Stage2
                            rankings={rec.stage2}
                            labelToModel={rec.metadata?.label_to_model}
                            aggregateRankings={rec.metadata?.aggregate_rankings}
                          />
                        </Accordion>
                        <Accordion title="The detailed answers" subtitle={`${rec.stage1?.length || 0} members answered`}>
                          <Stage1
                            responses={rec.stage1}
                            expectedModels={rec.stage1?.map((r) => r.model)}
                            errorsByModel={rec.metadata?.stage1_errors}
                          />
                        </Accordion>

                        {/* addressed gate */}
                        <div className="addressed-section">
                          {selectedPrompt.prompt.action_taken ? (
                            <div className="addressed">
                              <strong>Addressed:</strong> {selectedPrompt.prompt.action_taken}
                            </div>
                          ) : (
                            <button className="address-btn" onClick={() => setModal('address')}>
                              Mark addressed (what did you do with this?)
                            </button>
                          )}
                        </div>
                      </div>
                    )}
                  </div>
                )}
              </div>
            </div>
          </div>
        )}
      </main>

      {/* --- modals (proper forms, not native popups) --- */}
      {modal === 'new-agenda' && (
        <SimpleForm
          title="New agenda"
          label="Agenda title"
          hint="e.g. a monthly review, or a one-off question"
          placeholder="July 2026 review"
          kindSelector
          submitLabel="Create agenda"
          onSubmit={submitNewAgenda}
          onClose={() => setModal(null)}
        />
      )}
      {modal === 'add-topic' && (
        <SimpleForm
          title="New topic"
          label="Topic"
          hint='e.g. "Inocta CLI", "brain architecture"'
          placeholder="Inocta CLI"
          submitLabel="Add topic"
          onSubmit={submitAddTopic}
          onClose={() => setModal(null)}
        />
      )}
      {modal?.type === 'add-prompt' && (
        <PromptForm
          onSubmit={submitAddPrompt}
          onClose={() => setModal(null)}
        />
      )}
      {modal === 'address' && (
        <SimpleForm
          title="Mark addressed"
          label="What did you do with the board's advice?"
          hint="the addressed gate — advice that isn't acted on is waste"
          placeholder="e.g. Committed to the CLI-first roadmap; filed follow-up tickets to Max and Adrien."
          multiline
          submitLabel="Mark addressed"
          onSubmit={submitAddress}
          onClose={() => setModal(null)}
        />
      )}
      {modal === 'staged' && (
        <Modal title="Staged for Atlas" onClose={() => setModal(null)}>
          <p style={{ color: 'var(--body, #43505B)', fontSize: 14, lineHeight: 1.5 }}>
            The decision record was staged as a candidate:
          </p>
          <pre style={{
            background: 'var(--cardsoft, #F7F8F4)', padding: 12, borderRadius: '0.88rem',
            fontSize: 12, overflowX: 'auto', whiteSpace: 'pre-wrap', wordBreak: 'break-all',
          }}>{stagedPath}</pre>
          <p style={{ color: 'var(--muted, #5D6A70)', fontSize: 13 }}>
            An operator runs <code>/atlas absorb</code> to promote it to canonical fleet knowledge (through the gates, not around them).
          </p>
          <div className="modal-actions">
            <button className="btn-primary" onClick={() => setModal(null)}>Got it</button>
          </div>
        </Modal>
      )}
    </div>
  );
}
