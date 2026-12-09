"""Plan-only compact selected-gameweek layout."""
CSS = r"""
/* Selected-week Plan cards and always-reachable action menu. */
#manualplan .mp-pitch{padding:5px;background:var(--panel)}
#manualplan .mp-field{border:2px solid #78d996!important;border-radius:13px!important;background:repeating-linear-gradient(180deg,#44ad62 0 12.5%,#389d57 12.5% 25%)!important;padding:8px 4px!important;gap:4px!important}
#manualplan .mp-line{align-items:center;justify-content:space-evenly;gap:3px}
#manualplan .mp-pitchslot,#manualplan .mp-line>.mp-person,#manualplan .mp-bench>.mp-person{flex:0 1 19%;width:19%;min-width:0;max-width:116px}
#manualplan .mp-person:not(.mp-vacant){display:flex!important;flex-direction:column;gap:1px;min-width:0;padding:0;border:1px solid #ffffff36;border-radius:7px;background:#ffffff14;overflow:hidden}
#manualplan .mp-person .mp-portrait{height:clamp(44px,6vw,68px)!important;width:100%;min-height:0}
#manualplan .mp-person .mp-photo{width:100%;height:100%;object-fit:contain;object-position:center bottom}
#manualplan .mp-person .mp-name{background:#fff;color:#101b21;font-size:clamp(10px,1vw,13px)!important;line-height:1.15;min-height:16px;padding:2px 1px}
#manualplan .mp-person .mp-cardforecasts,#manualplan .mp-person .mp-cardweek{display:flex!important;flex-direction:column!important;gap:1px;min-width:0;padding:0!important;width:100%}
#manualplan .mp-card-fixtures{display:flex;gap:1px;min-width:0;align-items:center;overflow-x:auto;scrollbar-width:none}
#manualplan .mp-card-fixtures>.mp-fx{display:block;flex:1 0 auto;min-width:0;white-space:nowrap!important;font-size:clamp(9px,.85vw,12px)!important;line-height:1.2!important;padding:3px 1px!important}
#manualplan .mp-cardweek .mp-card-xpts{background:#36013a;color:#fff;font-size:clamp(10px,.9vw,13px)!important;line-height:1.2;padding:3px 1px}
#manualplan .mp-bench{justify-content:space-evenly;align-items:center;background:#64ae6d!important;border:1px solid #c7ebc8;border-radius:10px;padding:5px!important;margin-top:5px!important}
#manualplan .mp-person.mp-sub-eligible{outline:2px solid #ffdb70;outline-offset:1px}
#manualplan .mp-person.mp-sub-selected{outline:2px solid #5ddce7;outline-offset:1px}
#mpPopover.mp-pitch-pop{position:fixed;left:50%!important;top:50%!important;transform:translate(-50%,-50%);width:min(440px,calc(100vw - 24px))!important;max-height:calc(100dvh - 28px);padding:12px!important;font-size:14px!important}
#mpPopover.mp-pitch-pop .mp-pophead{gap:6px;padding-bottom:4px;flex-wrap:nowrap}
#mpPopover.mp-pitch-pop .mp-pophead b{font-size:17px!important}
#mpPopover.mp-pitch-pop .mp-pophead small{font-size:11px!important}
#mpPopover.mp-pitch-pop .mp-pophead .mp-mini{width:36px;height:44px}
#mpPopover.mp-pitch-pop .mp-close{min-width:32px;font-size:24px}
#mpPopover.mp-pitch-pop .mp-popstats{padding:6px 0;font-size:12px!important;gap:4px}
#mpPopover.mp-pitch-pop .mp-popstats b{font-size:16px!important}
#mpPopover.mp-pitch-pop .mp-popactions{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:5px;padding:5px 0}
#mpPopover.mp-pitch-pop .mp-popactions button{display:flex;flex-direction:row;align-items:center;justify-content:center;gap:3px;min-width:0;min-height:42px;font-size:18px!important;border:1px solid var(--line);border-radius:8px;padding:4px}
#mpPopover.mp-pitch-pop .mp-popactions button small{font-size:12px!important;line-height:1.2;padding:3px}
#mpPopover.mp-pitch-pop .mp-action-icon{min-width:0;height:auto;line-height:1}
#mpPopover.mp-pitch-pop .mp-eight{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:4px;padding:4px 0}
#mpPopover.mp-pitch-pop .mp-eight>div{padding:3px}
#mpPopover.mp-pitch-pop .mp-eight strong{font-size:10px;margin-bottom:2px}
#mpPopover.mp-pitch-pop .mp-eight .mp-fx{font-size:10px!important;padding:2px}
#mpPopover.mp-pitch-pop .mp-poplink{font-size:13px!important;padding:7px 3px}
@media(max-width:650px){
 #manualplan .mp-field{padding:5px 2px!important;gap:4px!important}
 #manualplan .mp-person .mp-portrait{height:44px!important}
 #manualplan .mp-person .mp-name{font-size:10px!important}
 #manualplan .mp-card-fixtures>.mp-fx{font-size:9px!important}
 #manualplan .mp-cardweek .mp-card-xpts{font-size:10px!important}
}
"""
def apply(page):
    anchor = "</style></head>"
    if page.count(anchor) != 1:
        raise RuntimeError("Plan compact style anchor changed")
    return page.replace(anchor, CSS + "\n" + anchor, 1)
