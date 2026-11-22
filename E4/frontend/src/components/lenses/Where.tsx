// "Where is this in the code?": every lens names the exact file and function it shows.
export function Where({ items }: { items: [string, string][] }) {
  return (
    <div className="where">
      <b>Where is this in the code?</b>
      {items.map(([file, why]) => <div key={file}><code>backend/app/engines/{file}</code><span>{why}</span></div>)}
    </div>
  )
}
