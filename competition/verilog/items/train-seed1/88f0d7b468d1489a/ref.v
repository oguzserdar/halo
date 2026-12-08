module engine_a01839 (
    input clk,
    input clr_n,
    input wr,
    input ce,
    input [7:0] par_in,
    output q
);
  reg [7:0] r;
  always @(posedge clk) begin
    if (!clr_n) r <= 8'd0;
    else if (wr) r <= par_in;
    else if (ce) r <= {r[6:0], 1'b0};
  end
  assign q = r[7];
endmodule
