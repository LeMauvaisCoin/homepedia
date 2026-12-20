import * as React from "react";
import { Command as CommandPrimitive } from "cmdk";
import { cn } from "cn";

import { InputGroup, InputGroupAddon } from "@/components/ui/input-group";
import { MagnifyingGlassIcon } from "@phosphor-icons/react/MagnifyingGlass";
import { CheckIcon } from "@phosphor-icons/react/Check";

function Command({
  className,
  ...props
}: React.ComponentProps<typeof CommandPrimitive>) {
  return (
    <CommandPrimitive
      data-slot="command"
      className={cn(
        "flex w-full min-h-0 flex-col overflow-hidden rounded-2xl bg-popover text-popover-foreground",
        className,
      )}
      {...props}
    />
  );
}

function CommandInput({
  className,
  ...props
}: React.ComponentProps<typeof CommandPrimitive.Input>) {
  return (
    <div data-slot="command-input-wrapper" className="px-4 pt-4 pb-2">
      <InputGroup className="h-11! rounded-xl! border-transparent bg-muted/75 focus-within:ring-2 focus-within:ring-brand/50 *:data-[slot=input-group-addon]:pl-3!">
        <CommandPrimitive.Input
          data-slot="command-input"
          className={cn(
            "w-full text-base sm:text-sm outline-hidden disabled:cursor-not-allowed disabled:opacity-50",
            className,
          )}
          {...props}
        />
        <InputGroupAddon>
          <MagnifyingGlassIcon className="size-4 shrink-0 opacity-50" />
        </InputGroupAddon>
      </InputGroup>
    </div>
  );
}

function CommandList({
  className,
  ref,
  ...props
}: React.ComponentProps<typeof CommandPrimitive.List>) {
  const viewport = React.useRef<HTMLDivElement>(null);
  React.useImperativeHandle<HTMLDivElement | null, HTMLDivElement | null>(
    ref,
    () => viewport.current,
    [],
  );

  React.useLayoutEffect(() => {
    const list = viewport.current;

    if (!list) return undefined;

    const updateFades = () => {
      const { scrollTop, scrollHeight, clientHeight } = list;
      const fade = Math.min(28, clientHeight / 4);
      const above = Math.max(0, Math.min(scrollTop, fade));

      const below = Math.max(
        0,
        Math.min(scrollHeight - clientHeight - scrollTop, fade),
      );

      list.style.setProperty("--fade-top", above + "px");
      list.style.setProperty("--fade-bottom", below + "px");
    };

    const observer = new ResizeObserver(updateFades);
    const results = list.querySelector("[cmdk-list-sizer]");
    observer.observe(list);

    if (results) observer.observe(results);
    list.addEventListener("scroll", updateFades, { passive: true });
    updateFades();

    return () => {
      observer.disconnect();
      list.removeEventListener("scroll", updateFades);
    };
  }, []);

  return (
    <CommandPrimitive.List
      ref={viewport}
      data-slot="command-list"
      className={cn(
        "max-h-[min(31rem,55dvh)] scroll-py-7 mask-[linear-gradient(transparent,black_var(--fade-top,0px),black_calc(100%_-_var(--fade-bottom,0px)),transparent)] overflow-x-hidden overflow-y-auto overscroll-contain px-3 pb-3 outline-none",
        className,
      )}
      {...props}
    />
  );
}

function CommandEmpty({
  className,
  ...props
}: React.ComponentProps<typeof CommandPrimitive.Empty>) {
  return (
    <CommandPrimitive.Empty
      data-slot="command-empty"
      className={cn("py-6 text-center text-sm", className)}
      {...props}
    />
  );
}

function CommandGroup({
  className,
  ...props
}: React.ComponentProps<typeof CommandPrimitive.Group>) {
  return (
    <CommandPrimitive.Group
      data-slot="command-group"
      className={cn(
        "overflow-hidden pt-2 text-foreground [&_[cmdk-group-items]]:grid sm:[&_[cmdk-group-items]]:grid-cols-2 [&_[cmdk-group-items]]:gap-1 **:[[cmdk-group-heading]]:px-2 **:[[cmdk-group-heading]]:py-2 **:[[cmdk-group-heading]]:text-xs **:[[cmdk-group-heading]]:font-semibold **:[[cmdk-group-heading]]:text-muted-foreground",
        className,
      )}
      {...props}
    />
  );
}

function CommandSeparator({
  className,
  ...props
}: React.ComponentProps<typeof CommandPrimitive.Separator>) {
  return (
    <CommandPrimitive.Separator
      data-slot="command-separator"
      className={cn("-mx-1 h-px bg-border", className)}
      {...props}
    />
  );
}

function CommandItem({
  className,
  children,
  ...props
}: React.ComponentProps<typeof CommandPrimitive.Item>) {
  return (
    <CommandPrimitive.Item
      data-slot="command-item"
      className={cn(
        "group/command-item relative flex cursor-pointer items-center gap-3 min-w-0 rounded-xl px-2.5 py-2.5 data-[checked=true]:bg-atlas-soft data-[checked=true]:text-atlas-ink text-sm outline-hidden select-none in-data-[slot=dialog-content]:rounded-lg! data-[disabled=true]:pointer-events-none data-[disabled=true]:opacity-50 not-data-[checked=true]:data-selected:bg-accent data-[checked=true]:data-selected:ring-1 data-[checked=true]:data-selected:ring-inset data-[checked=true]:data-selected:ring-brand/35 pointer-action:motion-safe:transition-colors pointer-action:motion-safe:duration-100 [&_svg]:pointer-events-none [&_svg]:shrink-0 [&_svg:not([class*='size-'])]:size-4 data-selected:*:[svg]:text-foreground",
        className,
      )}
      {...props}
    >
      {children}
      <CheckIcon
        weight="bold"
        className="ml-auto shrink-0 text-atlas! opacity-0 group-has-data-[slot=command-shortcut]/command-item:hidden group-data-[checked=true]/command-item:opacity-100"
      />
    </CommandPrimitive.Item>
  );
}

function CommandShortcut({
  className,
  ...props
}: React.ComponentProps<"span">) {
  return (
    <span
      data-slot="command-shortcut"
      className={cn(
        "ml-auto text-xs tracking-widest text-muted-foreground group-data-selected/command-item:text-foreground",
        className,
      )}
      {...props}
    />
  );
}

export {
  Command,
  CommandInput,
  CommandList,
  CommandEmpty,
  CommandGroup,
  CommandItem,
  CommandShortcut,
  CommandSeparator,
};
