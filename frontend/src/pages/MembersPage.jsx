import { useState } from 'react';
import './MembersPage.css';

/**
 * The board members page — one profile card per member + chair.
 * Photo on a purple background, name, title/lens, bio, personality.
 * Falls back to a purple monogram if the portrait image hasn't been generated.
 */
function Portrait({ member }) {
  const [failed, setFailed] = useState(false);
  const initials = (member.name || '?')
    .split(' ')
    .map((w) => w[0])
    .filter(Boolean)
    .slice(0, 2)
    .join('')
    .toUpperCase();

  if (failed || !member.photo) {
    return (
      <div className="member-portrait member-portrait-fallback">
        <span className="member-monogram">{initials}</span>
      </div>
    );
  }
  return (
    <div className="member-portrait">
      <img src={member.photo} alt={member.name} onError={() => setFailed(true)} />
    </div>
  );
}

function MemberCard({ member, isChair = false }) {
  const prov = member.provider;
  return (
    <div className={`member-card ${isChair ? 'member-card-chair' : ''}`}>
      <Portrait member={member} />
      {/* LLM provider badge — the visual cue of which model powers this seat */}
      {prov?.icon && (
        <div className="member-llm-badge" title={`Runs on ${prov.label}`}>
          <img src={prov.icon} alt={prov.label} onError={(e) => { e.target.style.display = 'none'; }} />
        </div>
      )}
      <div className="member-body">
        <div className="member-name">{member.name}</div>
        <div className="member-title">{member.title || member.lens}</div>
        {member.lens && !isChair && <div className="member-lens">{member.lens}</div>}
        {member.bio && <p className="member-bio">{member.bio}</p>}
        {member.personality && (
          <p className="member-personality">
            <span className="member-label">Personality</span> {member.personality}
          </p>
        )}
        <div className="member-model">
          {prov?.icon && <img className="model-inline-icon" src={prov.icon} alt="" onError={(e) => { e.target.style.display = 'none'; }} />}
          Runs on {prov?.label ? `${prov.label} · ` : ''}{member.model}
        </div>
      </div>
    </div>
  );
}

export default function MembersPage({ personas }) {
  if (!personas) {
    return <div className="members-page"><p className="loading">Loading the board…</p></div>;
  }
  return (
    <div className="members-page">
      <header className="members-head">
        <h1>The Board</h1>
        <p className="members-sub">
          Six external advisors, each a distinct expert lens, plus a chair who knows inocta from the inside.
          They deliberate independently, challenge each other anonymously, and the chair synthesizes a decision for us.
        </p>
      </header>

      <div className="members-grid">
        {personas.members.map((m) => (
          <MemberCard key={m.id} member={m} />
        ))}
      </div>

      <div className="chair-section">
        <h2>The Chair</h2>
        <MemberCard member={personas.chair} isChair />
      </div>
    </div>
  );
}
