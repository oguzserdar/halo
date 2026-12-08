module unit_f5ea48 (
    input clk,
    input clr_n,
    input ce,
    input ser_in,
    output reg [3:0] par_out
);
  always @(posedge clk) begin
    if (!clr_n) par_out <= 4'd0;
    else if (ce) par_out <= {par_out[2:0], ser_in};
  end
endmodule
