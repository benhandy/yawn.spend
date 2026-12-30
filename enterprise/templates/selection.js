// Only the visible input owns these files. No cross-navigation or server-side draft.
function replaceFiles(input, files) {
  const selection = new DataTransfer();
  files.forEach(file => selection.items.add(file));
  input.files = selection.files;
  input.dispatchEvent(new Event('change', {bubbles:true}));
}

document.addEventListener('change', event => {
  const input = event.target;
  if (!input.matches('#upload input[type=file]')) return;
  const files = [...input.files], tray = document.querySelector('#selection');
  const status = document.querySelector('#progress');
  status.textContent = files.length ? files.length+' selected · Nothing saved.' : 'Selection cleared.';
  tray.replaceChildren();
  if (!files.length || !window.DataTransfer) return;
  if (files.length > Number(input.dataset.limit)) {
    status.textContent = 'Too many files. Choose up to '+input.dataset.limit+' together.';
    return;
  }
  const list = document.createElement('ul');
  const action = (text, run) => {
    const button = document.createElement('button');
    button.type = 'button';
    button.textContent = text;
    button.onclick = () => { if (!input.disabled) run(); };
    return button;
  };
  files.forEach((file, index) => {
    const item = document.createElement('li'), name = document.createElement('bdi');
    name.textContent = file.name;
    const remove = action('Remove', () => {
      replaceFiles(input, files.filter((_,i)=>i!==index));
      (tray.querySelectorAll('button')[index] || input).focus();
    });
    remove.setAttribute('aria-label','Remove '+file.name+' from selection');
    item.append(name, remove);
    list.append(item);
  });
  const add = action('Add files', () => {
    const picker = document.createElement('input');
    picker.type = 'file';
    picker.multiple = true;
    picker.accept = input.accept;
    picker.onchange = () => {
      if (!input.isConnected || input.disabled || !add.isConnected) return;
      replaceFiles(input, [...files,...picker.files]);
      (tray.querySelector('li button') || input).focus();
    };
    picker.click();
  });
  tray.append(list, add, action('Clear selection', () => {
    replaceFiles(input, []);
    input.focus();
  }));
});
