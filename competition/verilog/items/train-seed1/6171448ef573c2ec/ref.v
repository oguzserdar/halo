module stage_922eb2 (
    input clk,
    input clr,
    input ce,
    input ser_in,
    output reg [6:0] par_out
);
  always @(posedge clk) begin
    if (clr) par_out <= 7'd0;
    else if (ce) par_out <= {ser_in, par_out[6:1]};
  end
endmodule
