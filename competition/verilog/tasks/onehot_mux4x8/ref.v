module onehot_mux4x8 (
  input  [3:0] sel,
  input  [7:0] d0,
  input  [7:0] d1,
  input  [7:0] d2,
  input  [7:0] d3,
  output reg [7:0] y
);
  always @* begin
    case (sel)
      4'b0001: y = d0;
      4'b0010: y = d1;
      4'b0100: y = d2;
      4'b1000: y = d3;
      default: y = 8'h00;
    endcase
  end
endmodule
