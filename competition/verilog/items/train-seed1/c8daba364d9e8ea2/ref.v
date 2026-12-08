module unit_c60143 (
    input clk,
    input srst_n,
    input capture,
    input step,
    input [4:0] word,
    output bit_out
);
  reg [4:0] r;
  always @(posedge clk) begin
    if (!srst_n) r <= 5'd0;
    else if (capture) r <= word;
    else if (step) r <= {r[3:0], 1'b0};
  end
  assign bit_out = r[4];
endmodule
