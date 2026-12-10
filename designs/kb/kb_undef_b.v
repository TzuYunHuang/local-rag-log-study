module kb_undef_b(input p, output r, input dbg_in);
  sync_cell u0 (.d(p), .q(r));
endmodule
