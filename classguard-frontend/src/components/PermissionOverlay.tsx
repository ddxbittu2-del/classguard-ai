export function PermissionOverlay({ onRetry }: { onRetry: () => void }) {
  return (
    <div className="fixed inset-0 z-50 bg-black/80 backdrop-blur-sm flex items-center justify-center p-4">
      <div className="cg-card max-w-lg w-full p-8">
        <div className="text-4xl mb-3">🎤</div>
        <h2 className="text-xl font-bold mb-2">Microphone access blocked</h2>
        <p className="text-sm text-muted-foreground mb-5">
          ClassGuard AI needs your microphone to monitor live class audio. Enable it in your browser:
        </p>
        <ol className="text-sm space-y-2 list-decimal list-inside mb-6 text-foreground/90">
          <li>Click the 🔒 lock icon in the address bar.</li>
          <li>Find "Microphone" in site settings.</li>
          <li>Change it from "Block" to "Allow".</li>
          <li>Reload the page if needed.</li>
        </ol>
        <button onClick={onRetry} className="cg-btn w-full">Try Again</button>
      </div>
    </div>
  );
}
