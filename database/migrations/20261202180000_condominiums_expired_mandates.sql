-- An expired mandate with a declared successor is not a current mandate
-- either: the indicator now counts it, LEM-66.

update public.indicators
set definition = 'Copropriétés sans mandat de syndic déclaré, ou dont le mandat a expiré, qu''un successeur soit déclaré ou non : son mandat n''a pas encore commencé.'
where theme = 'condominiums' and code = 'without_manager';
