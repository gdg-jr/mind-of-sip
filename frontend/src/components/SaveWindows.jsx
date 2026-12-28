import Modal from './Modal.jsx';

// V83: the three small pop-ups of the save-on-request rule. Each is a plain Modal (same frame as the other windows).

// After the list was saved (the Update button, or Yes at logout). At logout the list is about to leave the screen, so the Export list to Excel
// button is offered here and Log out finishes the job; otherwise only OK.
export function SavedNotice({ onClose, onExport, onLogout }) {
  return (
    <Modal id="savedmodal" label="Your list is saved" title="Updated" maxWidth={480} lockBackdrop onClose={onLogout || onClose}>
      <p id="saved_msg">The data is updated for your portfolio. Please use the 'Export list to Excel' to get the updated list with you.</p>
      <div className="bar" style={{ justifyContent: 'flex-end' }}>
        {onExport && <button id="saved_export" className="primary" onClick={onExport}>Export list to Excel</button>}
        {onLogout ? <button id="saved_logout" onClick={onLogout}>Log out</button> : <button id="saved_ok" className="primary" onClick={onClose}>OK</button>}
      </div>
    </Modal>
  );
}

// At Log out with unsaved changes: Yes saves them, No throws them away and logs out, Cancel stays on the page.
export function LogoutAsk({ changes, busy, onYes, onNo, onCancel }) {
  return (
    <Modal id="logoutmodal" label="Unsaved changes" title="Unsaved changes" maxWidth={480} lockBackdrop onClose={onCancel}>
      <p id="logout_msg">{changes === 1 ? '1 line of your list is' : changes + ' lines of your list are'} not saved yet. Should your saved list be updated before you log out?</p>
      <div className="bar" style={{ justifyContent: 'flex-end' }}>
        <button id="logout_yes" className="primary" disabled={busy} onClick={onYes}>{busy ? 'Saving…' : 'Yes, update'}</button>
        <button id="logout_no" disabled={busy} onClick={onNo}>No, log out without saving</button>
        <button id="logout_cancel" disabled={busy} onClick={onCancel}>Cancel</button>
      </div>
    </Modal>
  );
}

// Importing a file that is not the same as the saved list (only asked when the account already has a saved list).
export function ImportAsk({ onYes, onNo }) {
  return (
    <Modal id="importmodal" label="Import differs" title="Import" maxWidth={480} lockBackdrop onClose={onNo}>
      <p id="import_msg">The import file and what the system has is not the same. Are you sure you want to do that?</p>
      <p className="muted">Nothing is saved by the import itself; the lines blink until you use Update my saved list (or answer Yes when you log out).</p>
      <div className="bar" style={{ justifyContent: 'flex-end' }}>
        <button id="import_yes" className="primary" onClick={onYes}>Yes, import</button>
        <button id="import_no" onClick={onNo}>No</button>
      </div>
    </Modal>
  );
}
