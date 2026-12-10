module clk_gate_ctl(input en, input force_on, input dbg_in, output gclk_en);
  wire stable, pre;
  assign pre = en & stable;
  assign stable = pre | force_on;
  assign gclk_en = stable;
endmodule
