module core_013881 (
    input clk,
    input srst,
    input capture,
    input step,
    input [6:0] word,
    output bit_out
);
  reg [6:0] r;
  always @(posedge clk) begin
    if (srst) r <= 7'd0;
    else if (capture) r <= word;
    else if (step) r <= {r[5:0], 1'b0};
  end
  assign bit_out = r[6];
endmodule
